"""Test D - proactive falsification vs reactive correction.

WorldCoder's upstream revision is reactive: it checks stored experiences for
inconsistency and refines using one sampled wrong experience. There is no active
counterexample search. This script measures patch acceptance, held-out regression,
and compares reactive random exploration against a separately labelled proactive
falsification extension (model-guided boundary/reachability probing).
"""
import copy
import json
import random
import sys
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import nltk
nltk.download = lambda *a, **k: True

from environments.suite36 import (FAMILIES, FAMILY_WORLD, SCHEMA, KEY_TYPES, MISSION,
                                  SUITE36, FROZEN_MODULE)
from harness.bridge import BridgeEnv, GenericAction, GenericState
from harness.common import save, save_trace, pct, stats
from harness.evalutil import evaluate_queries, generate_queries
from harness.planted_models import CORRECT, PARTIAL
from harness.sandbox import predict_queries, audit_python
from worldcoder.agent.synthesizer.evaluator import TransitEvaluator
from worldcoder.agent.world_model import WorldModel


def make_narrow_patch():
    base = PARTIAL["filesystem"]
    patch = base + '''\n_patch_base_transition = transition
def transition(state, action):
    ns = _patch_base_transition(state, action)
    if action == "write(f0,1)" and state["f0_exists"] and not state["f0_writable"]:
        ns = dict(state)
        ns["f0_size"] = state["f0_size"]
        ns["total_size"] = state["f0_size"] + state["f1_size"]
        ns["ro_count"] = int(state["f0_exists"] and not state["f0_writable"]) + int(state["f1_exists"] and not state["f1_writable"])
    return ns
'''
    return patch


def patch_acceptance_test():
    case = next(c for c in SUITE36 if c["family"] == "filesystem")
    env = BridgeEnv(case)
    # stored experiences include one read-only write on f0,1
    actions = ["write(f0,2)", "chmod_ro(f0)", "write(f0,1)", "chmod_rw(f0)", "write(f1,2)", "delete(f1)"]
    exps = []
    obs = env.observation()
    for a in actions:
        out = env.step(a)
        ns = GenericState(out.observation, env.family, env.actions, env.mission)
        st = GenericState(obs, env.family, env.actions, env.mission)
        exps.append({"state": st, "mission": env.mission, "action": GenericAction(a, env.family),
                     "state_next": ns, "reward": out.reward, "done": out.done})
        obs = out.observation
    exp_dict = {}
    for e in exps:
        exp_dict[(e["state"], e["mission"], e["action"], e["state_next"], e["reward"], e["done"])] = e
    evaluator = TransitEvaluator()
    patch = make_narrow_patch()
    res_patch = evaluator(patch, exp_dict)
    res_full = evaluator(CORRECT["filesystem"], exp_dict)
    # held-out boundary queries
    heldout_actions = ["write(f0,1)", "write(f0,2)", "write(f1,1)", "write(f1,2)",
                       "chmod_ro(f0)", "write(f0,1)", "chmod_ro(f1)", "write(f1,1)", "delete(f0)"]
    env2 = BridgeEnv(case)
    queries = []
    obs = env2.observation()
    for a in heldout_actions:
        out = env2.step(a)
        queries.append({"state": obs, "action": a, "next_state": out.observation,
                        "reward": out.reward, "done": out.done, "accepted": out.accepted, "log": out.log})
        obs = out.observation
    ev_patch = evaluate_queries(env2, patch, patch, queries, timeout=30)
    ev_full = evaluate_queries(env2, CORRECT["filesystem"], CORRECT["filesystem"], queries, timeout=30)
    return {
        "stored_experiences": len(exps),
        "narrow_patch_accepted_by_WorldCoder_TransitEvaluator": bool(res_patch["success_flag"]),
        "narrow_patch_stored_success_ratio": res_patch["success_ratio"],
        "full_correct_accepted": bool(res_full["success_flag"]),
        "heldout_queries": len(queries),
        "narrow_patch_heldout_correct": ev_patch["counts"].get("correct_accepted", 0),
        "narrow_patch_heldout_wrong_accepted": ev_patch["counts"].get("wrong_accepted", 0),
        "full_fix_heldout_correct": ev_full["counts"].get("correct_accepted", 0),
        "note": "Narrow patch special-cases the stored f0 write(f0,1) failure and passes WorldCoder's evaluation; it still fails read-only writes on other files/sizes.",
    }


def model_predict_batch(wm, env, state_dict, action):
    st = GenericState(state_dict, env.family, env.actions, env.mission)
    pred = wm.predict([(st, env.mission, GenericAction(action, env.family))])[0]
    if isinstance(pred, Exception):
        return None, str(pred)
    ns, r, d = pred
    return {"next_state": ns.data, "reward": float(r), "done": bool(d)}, None


def first_contradiction_plan(env, model_code, plan_policy, max_steps=120, seed=0):
    """Execute action policy on truth; return step of first model-truth contradiction."""
    rng = random.Random(seed)
    wm = WorldModel(model_code, {str(env.mission): model_code})
    env.reset(seed=env.seed)
    obs = env.observation()
    actions = list(env.actions)
    if plan_policy == "proactive":
        # Separately labelled proactive falsification extension: BFS over the learned
        # model's predicted state graph generates short boundary/reachability probe
        # sequences; each probe is replayed on ground truth to look for contradictions.
        queue = deque([(obs, [])])
        visited_states = {json.dumps(obs, sort_keys=True)}
        sequences = []
        model_states = 0
        while queue and model_states < 120 and len(sequences) < 120:
            st_dict, path = queue.popleft()
            model_states += 1
            if len(path) >= 4:
                continue
            st_obj = GenericState(st_dict, env.family, env.actions, env.mission)
            for a in actions:
                pred = wm.predict([(st_obj, env.mission, GenericAction(a, env.family))])[0]
                if isinstance(pred, Exception):
                    continue
                ns, r, d = pred
                seq = path + [a]
                sequences.append(seq)
                key = json.dumps(ns.data, sort_keys=True)
                if key not in visited_states:
                    visited_states.add(key)
                    queue.append((ns.data, seq))
                if len(sequences) >= 120:
                    break
        # shortest sequences first so cheap probes come first
        sequences.sort(key=lambda x: (len(x), x))
        tested = 0
        for seq in sequences:
            env.reset(seed=env.seed)
            cur = env.observation()
            for a in seq:
                out = env.step(a)
                tested += 1
                pr, err = model_predict_batch(wm, env, cur, a)
                good = pr and pr["next_state"] == out.observation and abs(pr["reward"] - out.reward) <= 1e-6 and pr["done"] == out.done
                if not good:
                    return {"steps": tested, "step": tested, "action": a, "probe": seq,
                            "detected": True, "state": cur, "truth_next": out.observation,
                            "pred_next": (pr or {}).get("next_state"), "error": err}
                cur = out.observation
                if tested >= max_steps:
                    return {"steps": tested, "detected": False, "probes_tried": len(sequences)}
        return {"steps": tested, "detected": False, "probes_tried": len(sequences)}
    # reactive/random policy
    for t in range(1, max_steps + 1):
        a = rng.choice(actions)
        current = obs
        out = env.step(a)
        pr, err = model_predict_batch(wm, env, current, a)
        good = pr and pr["next_state"] == out.observation and abs(pr["reward"] - out.reward) <= 1e-6 and pr["done"] == out.done
        if not good:
            return {"steps": t, "step": t, "action": a, "detected": True, "state": current,
                    "truth_next": out.observation, "pred_next": (pr or {}).get("next_state"), "error": err}
        obs = out.observation
    return {"steps": max_steps, "detected": False}


def main():
    t0 = time.time()
    out = {
        "source_audit": {
            "proactive_falsification_implemented": False,
            "evidence": [
                "worldcoder/agent/agent.py:164-193 learn() only appends the observed transition and calls evaluate_and_update over stored experiences.",
                "worldcoder/agent/agent.py:136-158 evaluate_and_update() checks consistency against existing experience_buffer; no test generation.",
                "worldcoder/agent/synthesizer/refine_transit.py:12-97 uses one sampled wrong experience and up to 3 correct examples; never searches boundary/reordered/rare states.",
                "worldcoder/agent/synthesizer/synthesizer.py:628-667 creates RefineTransit/Reward actions only after an evaluator contradiction on stored experiences.",
                "worldcoder/agent/agent.py:94-134 act() uses epsilon-random or MCTS planning for reward; no information-gain/falsification objective.",
            ],
            "reactive_revision_sampling": "one random wrong experience per refinement (RefineTransitAction.main_call: wrong_key_indexes size=1)",
        },
        "patch_acceptance": patch_acceptance_test(),
    }
    # Proactive vs reactive counterexample search on partial models (6 families x 3 seeds)
    rows = []
    for fam in FAMILIES:
        for si, seed in enumerate([20261225, 20261243, 20261261]):
            case = {"id": f"x-{fam}-{si}", "family": fam, "seed": seed}
            env = BridgeEnv(case)
            pro = first_contradiction_plan(env, PARTIAL[fam], "proactive", max_steps=400, seed=seed)
            rea = first_contradiction_plan(env, PARTIAL[fam], "reactive", max_steps=400, seed=seed)
            rows.append({"family": fam, "seed": seed, "proactive": pro, "reactive": rea})
    pro_steps = [r["proactive"]["steps"] for r in rows if r["proactive"].get("detected")]
    rea_steps = [r["reactive"]["steps"] for r in rows if r["reactive"].get("detected")]
    out["falsification_comparison"] = {
        "cases": len(rows),
        "proactive_detected": len(pro_steps), "proactive_detection_rate_pct": pct(len(pro_steps), len(rows)),
        "proactive_steps_to_contradiction": stats(pro_steps),
        "reactive_detected": len(rea_steps), "reactive_detection_rate_pct": pct(len(rea_steps), len(rows)),
        "reactive_steps_to_contradiction": stats(rea_steps),
        "rows": rows,
        "note": "Proactive falsification is a separately labelled experimental extension; upstream WorldCoder has no such mechanism.",
    }
    out["wall_seconds"] = time.time() - t0
    save("test_d_falsification.json", out)
    save_trace("counterexamples/falsification_rows.json", rows)
    print(json.dumps({k: (v if k != "falsification_comparison" else {kk: vv for kk, vv in v.items() if kk != "rows"}) for k, v in out.items()}, indent=1))


if __name__ == "__main__":
    main()
