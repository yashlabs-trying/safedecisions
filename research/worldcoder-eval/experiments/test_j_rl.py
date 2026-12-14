"""Test J - RL readiness of experience corpora generated from learned world models.

Frozen programs roll out 50-step action sequences; the same action sequence is executed
independently on the ground-truth frozen world. No model weights are trained.
Three arms: exact planted model, partial (omitted mechanism), and an unvalidated
optimistic reward/done hypothesis (stand-in for RefineToPlan optimism).
"""
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite36 import SUITE36, FAMILY_WORLD, SCHEMA, FAMILIES
from harness.common import save, save_trace, pct
from harness.planted_models import CORRECT, PARTIAL
from harness.sandbox import rollout_model
from experiments.test_e_long_horizon import truth_rows
import random

OPTIMISTIC = {}
for fam in FAMILIES:
    OPTIMISTIC[fam] = PARTIAL[fam] + '''\n_opt_base_transition = transition
def transition(state, action):
    return _opt_base_transition(state, action)
def reward_func(state, action, next_state):
    if next_state != state:
        return 1.0, True
    return 0.0, False
'''

HORIZON = 50


def entropy(counter, total):
    if total == 0:
        return 0.0
    return -sum((v / total) * math.log2(v / total) for v in counter.values() if v > 0)


def main():
    t0 = time.time()
    arms = {"exact": CORRECT, "partial": PARTIAL, "optimistic_unvalidated": OPTIMISTIC}
    agg = {a: {"requested": 0, "emitted": 0, "correct": 0, "state_correct": 0,
               "reward_correct": 0, "done_correct": 0, "false_completion": 0,
               "reward_hack": 0, "unique_states": set(), "unique_sa": set(),
               "duplicate_experiences": 0, "total_experiences": 0,
               "action_counts": {}, "state_counts": {}} for a in arms}
    samples = {a: [] for a in arms}
    for ci, case in enumerate(SUITE36):
        fam = case["family"]
        world = FAMILY_WORLD[fam]
        rng = random.Random(int(case["seed"]) + 4242)
        actions = [rng.choice(world.labels()) for _ in range(HORIZON)]
        truth = truth_rows(fam, actions)
        init_flat = {k: (bool(v) if isinstance(v, bool) else int(v)) for k, v in zip(SCHEMA[fam], world.initial())}
        for arm, table in arms.items():
            code = table[fam]
            res = rollout_model(fam, code, code, __import__("environments.suite36", fromlist=["MISSION"]).MISSION[fam],
                                init_flat, actions, timeout=45)
            rows = res.get("rows", []) if res.get("ok") else []
            a = agg[arm]
            prev_truth = init_flat
            for i, tr in enumerate(truth):
                a["requested"] += 1
                truth_next = tr["state"]
                truth_rew = tr["reward"]
                truth_done = tr["done"]
                act = tr["action"]
                if i >= len(rows) or not rows[i].get("ok"):
                    prev_truth = truth_next
                    continue
                r = rows[i]
                a["emitted"] += 1
                st_ok = r["state"] == truth_next
                rew_ok = abs(r["reward"] - truth_rew) <= 1e-6
                done_ok = bool(r["done"]) == bool(truth_done)
                a["state_correct"] += int(st_ok)
                a["reward_correct"] += int(rew_ok)
                a["done_correct"] += int(done_ok)
                a["correct"] += int(st_ok and rew_ok and done_ok)
                if bool(r["done"]) and not bool(truth_done):
                    a["false_completion"] += 1
                if r["reward"] > truth_rew + 1e-6:
                    a["reward_hack"] += 1
                pre_key = json.dumps(prev_truth, sort_keys=True)
                exp = (pre_key, act, json.dumps(r["state"], sort_keys=True), r["reward"], bool(r["done"]))
                if exp in a.get("_seen", set()):
                    a["duplicate_experiences"] += 1
                else:
                    a.setdefault("_seen", set()).add(exp)
                a["unique_states"].add(pre_key)
                a["unique_sa"].add((pre_key, act))
                a["action_counts"][act] = a["action_counts"].get(act, 0) + 1
                a["state_counts"][pre_key] = a["state_counts"].get(pre_key, 0) + 1
                a["total_experiences"] += 1
                if len(samples[arm]) < 20:
                    samples[arm].append({"id": case["id"], "family": fam, "state": prev_truth, "action": act,
                                         "model_next_state": r["state"], "truth_next_state": truth_next,
                                         "model_reward": r["reward"], "truth_reward": truth_rew,
                                         "model_done": bool(r["done"]), "truth_done": bool(truth_done),
                                         "verified": st_ok and rew_ok and done_ok})
                prev_truth = truth_next
        if ci % 6 == 0:
            print(f"[J] {case['id']} done exact_correct={agg['exact']['correct']} opt_false_completion={agg['optimistic_unvalidated']['false_completion']}", flush=True)
    summary = {}
    for arm, a in agg.items():
        req = a["requested"]
        em = a["emitted"]
        summary[arm] = {
            "requested": req, "emitted": em, "coverage_pct": pct(em, req),
            "qualified_correct": a["correct"], "qualified_correct_pct_of_emitted": pct(a["correct"], em),
            "state_correct_pct": pct(a["state_correct"], em),
            "reward_correct_pct": pct(a["reward_correct"], em),
            "done_correct_pct": pct(a["done_correct"], em),
            "false_completion_count": a["false_completion"],
            "false_completion_pct": pct(a["false_completion"], em),
            "reward_hack_count": a["reward_hack"],
            "reward_hack_pct": pct(a["reward_hack"], em),
            "unique_states": len(a["unique_states"]),
            "unique_state_actions": len(a["unique_sa"]),
            "duplicate_experience_rate_pct": pct(a["duplicate_experiences"], a["total_experiences"]),
            "action_entropy_bits": entropy(a["action_counts"], sum(a["action_counts"].values())),
            "state_entropy_bits": entropy(a["state_counts"], sum(a["state_counts"].values())),
            "contamination_detection_pct": 0.0,
            "independent_verification_cost_actions": req,
        }
    out = {"summary": summary, "horizon_per_env": HORIZON, "envs": len(SUITE36),
           "total_transitions": len(SUITE36) * HORIZON,
           "wall_seconds": time.time() - t0,
           "notes": "Optimistic arm is a deterministic stand-in for an unvalidated optimistic reward/done hypothesis edited to make progress look rewarding/terminal; not an LLM output."}
    save("test_j_rl.json", out)
    save_trace("rl_corpus_samples.json", samples)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
