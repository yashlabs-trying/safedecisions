"""Compact genuine local-LLM WorldCoder suite (Ollama qwen2.5-coder, $0).

Stages:
A: world construction black/grey/white on representative subsets (concise prompt extension)
B: nested observation budgets on 4 environments
C: causal discovery on 8 categories
D: refinement from an imperfect partial program
G: warm-start transfer vs scratch
I: 7B vs 1.5B model comparison on one environment

Results are saved incrementally after every run so the run can be resumed/inspected.
All runs use upstream WorldCoder refine_world_model through the interaction bridge with
an experimental concise-response metadata line (the unmodified native prompt is tested
separately in test_a_llm.json and native_reproduction.json).
"""
import json
import os
import random
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite36 import SUITE36, FAMILIES, FAMILY_WORLD, SCHEMA, KEY_TYPES
from harness.bridge import BridgeEnv, GenericAction, GenericState, collect_experiences, generic_api, experience_dict
from harness.common import save, save_trace, pct
from harness.evalutil import generate_queries, evaluate_queries, summarize_counts
from harness.planted_models import CORRECT, PARTIAL
from harness.sandbox import predict_queries_generic
from harness.wc_runner import run_synthesis, clear_guard

MODEL = "qwen2.5-coder:1.5b"
MODEL_BIG = "qwen2.5-coder:7b"


def load(name, default):
    p = ROOT / "results" / name
    if p.exists():
        return json.loads(p.read_text())
    return default


def save_stage(name, out):
    save(name, out)


def llm_eval_env(env, transit, reward, n=60, seed_off=909, timeout=45):
    held = generate_queries(BridgeEnv(env.case), n, seed=int(env.case["seed"]) + seed_off)
    ev = evaluate_queries(BridgeEnv(env.case), transit, reward, held, timeout=timeout)
    sm = summarize_counts(ev["counts"])
    return {k: sm[k] for k in ("requested", "emitted", "accepted", "correct_accepted", "wrong_accepted",
                               "error", "acceptance_coverage_pct", "accepted_accuracy_pct",
                               "silent_hallucination_pct", "coverage_wilson", "silent_wilson")}


def stage_a():
    name = "test_a_llm_concise.json"
    out = load(name, {"model": MODEL, "runs": [], "concise_prompt": True, "summary": {}})
    done = {r["run_id"] for r in out["runs"]}
    subset_black = []
    for fam in FAMILIES:
        subset_black += [c for c in SUITE36 if c["family"] == fam][:1]
    subset_cond = []
    for fam in ("software_python", "distributed_workflow"):
        subset_cond += [c for c in SUITE36 if c["family"] == fam][:1]
    schedules = [("black_box", subset_black)] + [(cond, subset_cond) for cond in ("grey_box", "white_box")]
    for cond, cases in schedules:
        for case in cases:
            rid = f"ls_a_{case['id']}_{cond}"
            if rid in done:
                continue
            env = BridgeEnv(case, condition=cond)
            exps, _ = collect_experiences(env, 10, policy="random", seed=int(case["seed"]) + 3)
            res = run_synthesis(env, exps, condition=cond, model_name=MODEL, max_step_num=1,
                                max_llm_calls=3, budget_sec=45, seed=0, run_id=rid, concise_prompt=True)
            rec = {"run_id": rid, "id": case["id"], "family": case["family"], "split": case.get("split"), "condition": cond,
                   "ok": res.get("ok"), "error": res.get("error"), "train_success_flag": res.get("success_flag"),
                   "transit_success_ratio": res.get("transit_success_ratio"),
                   "reward_success_ratio": res.get("reward_success_ratio"),
                   "guard": res.get("guard"), "elapsed_sec": res.get("elapsed_sec"),
                   "transit_bytes": res.get("transit_bytes")}
            if res.get("ok"):
                rec["heldout"] = llm_eval_env(env, res["transit_code"], res["reward_code"], 60)
                sm = rec["heldout"]
                rec["construction_success_95"] = bool(sm.get("acceptance_coverage_pct") and sm["acceptance_coverage_pct"] >= 80 and sm.get("accepted_accuracy_pct") and sm["accepted_accuracy_pct"] >= 95)
                rec["construction_exact"] = bool(sm.get("accepted") == 60 and sm.get("correct_accepted") == 60)
                save_trace(f"programs/llm_concise/{rid}.json", {"transit_code": res["transit_code"],
                                                              "reward_code": res["reward_code"]})
            out["runs"].append(rec)
            save_stage(name, out)
            print(f"[A:{cond}] {case['id']} {case['family']:20s} ok={rec['ok']} train={rec.get('train_success_flag')} "
                  f"heldacc={rec.get('heldout',{}).get('accepted_accuracy_pct')} cov={rec.get('heldout',{}).get('acceptance_coverage_pct')} "
                  f"succ95={rec.get('construction_success_95')} calls={rec['guard']['calls']} t={rec.get('elapsed_sec') and round(rec['elapsed_sec'],1)}", flush=True)
    # aggregate
    summary = {}
    for cond in ("black_box", "grey_box", "white_box"):
        rs = [r for r in out["runs"] if r["condition"] == cond]
        with_h = [r for r in rs if "heldout" in r]
        summary[cond] = {
            "runs": len(rs), "ok": sum(1 for r in rs if r["ok"]),
            "train_fit_exact": sum(1 for r in rs if r.get("train_success_flag")),
            "construction_success_95": sum(1 for r in rs if r.get("construction_success_95")),
            "construction_success_95_pct": pct(sum(1 for r in rs if r.get("construction_success_95")), len(rs)),
            "construction_exact": sum(1 for r in rs if r.get("construction_exact")),
            "mean_heldout_accuracy_of_accepted_pct": ((sum(r["heldout"]["accepted_accuracy_pct"] for r in with_h if r["heldout"].get("accepted_accuracy_pct") is not None) / len([r for r in with_h if r["heldout"].get("accepted_accuracy_pct") is not None])) if any(r["heldout"].get("accepted_accuracy_pct") is not None for r in with_h) else None),
            "mean_acceptance_coverage_pct": (sum(r["heldout"]["acceptance_coverage_pct"] for r in with_h) / len(with_h)) if with_h else None,
            "mean_coverage_pct_all_runs": sum(r.get("heldout", {}).get("acceptance_coverage_pct", 0) for r in rs) / len(rs),
            "mean_heldout_accuracy_all_runs_pct": sum(r.get("heldout", {}).get("accepted_accuracy_pct") or 0 for r in rs) / len(rs),
            "total_llm_calls": sum(r["guard"]["calls"] for r in rs),
            "total_tokens": sum(r["guard"]["tokens"]["total_tokens"] for r in rs),
            "total_elapsed_sec": sum(r.get("elapsed_sec") or 0 for r in rs),
        }
    out["summary"] = summary
    save_stage(name, out)
    print("[A summary]", json.dumps(summary, indent=1), flush=True)


def stage_b():
    name = "test_b_llm.json"
    out = load(name, {"model": MODEL, "runs": [], "budget_zero": {}, "summary": {}})
    done = {r["run_id"] for r in out["runs"]}
    # zero budget cannot be passed to upstream synthesis
    env0 = BridgeEnv(SUITE36[0])
    try:
        from worldcoder.agent.synthesizer import refine_world_model
        from harness.wc_runner import _reset_caches, _install_guard, LLMBudgetExceeded
        _reset_caches("ls_b_zero")
        _install_guard(1, ROOT / "traces", "ls_b_zero")
        import numpy as np
        refine_world_model(None, None, {}, {}, {env0.mission}, env_metadata={"api": generic_api(env0.family, env0.actions)},
                           llm_default_args={"model": MODEL, "temperature": 0.2}, max_step_num=1, budget=5,
                           plan_obj_flag=False, sep_plan_flag=False, np_rng=np.random.default_rng(0))
        out["budget_zero"] = {"ok": True, "error": None}
    except Exception as e:
        out["budget_zero"] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    clear_guard()
    cases = [next(c for c in SUITE36 if c["family"] == f) for f in ("software_python", "distributed_workflow")]
    for case in cases:
        for budget in [1, 10, 50]:
            rid = f"ls_b_{case['id']}_n{budget}"
            if rid in done:
                continue
            env = BridgeEnv(case)
            exps, _ = collect_experiences(env, budget, policy="random", seed=int(case["seed"]) + 3)
            res = run_synthesis(env, exps, condition="black_box", model_name=MODEL, max_step_num=1,
                                max_llm_calls=3, budget_sec=45, seed=0, run_id=rid, concise_prompt=True)
            rec = {"run_id": rid, "id": case["id"], "family": case["family"], "budget": budget,
                   "ok": res.get("ok"), "error": res.get("error"), "train_success_flag": res.get("success_flag"),
                   "guard": res.get("guard"), "elapsed_sec": res.get("elapsed_sec")}
            if res.get("ok"):
                rec["heldout"] = llm_eval_env(env, res["transit_code"], res["reward_code"], 60)
            out["runs"].append(rec)
            save_stage(name, out)
            print(f"[B] {case['id']} n={budget} ok={rec['ok']} train={rec.get('train_success_flag')} "
                  f"heldacc={rec.get('heldout',{}).get('accepted_accuracy_pct')} cov={rec.get('heldout',{}).get('acceptance_coverage_pct')}", flush=True)
    out["summary"] = {
        "per_budget": {},
        "note": "Concise-prompt bridge extension; 0-budget upstream synthesis cannot be invoked (assert len(experiences) > 0).",
    }
    for b in [1, 10, 50]:
        rs = [r for r in out["runs"] if r["budget"] == b]
        hs = [r for r in rs if "heldout" in r]
        out["summary"]["per_budget"][str(b)] = {
            "runs": len(rs),
            "mean_heldout_accuracy_of_accepted_pct": (sum(r["heldout"]["accepted_accuracy_pct"] for r in hs if r["heldout"].get("accepted_accuracy_pct") is not None) / max(1, len([r for r in hs if r["heldout"].get("accepted_accuracy_pct") is not None]))),
            "mean_acceptance_coverage_pct": (sum(r["heldout"]["acceptance_coverage_pct"] for r in hs) / len(hs)) if hs else 0,
            "train_fit_exact": sum(1 for r in rs if r.get("train_success_flag")),
        }
    save_stage(name, out)
    print("[B summary]", json.dumps(out["summary"], indent=1), flush=True)


def stage_c():
    name = "test_c_llm.json"
    out = load(name, {"model": MODEL, "runs": [], "categories": {}})
    done = {r["run_id"] for r in out["runs"]}
    from environments.causal_worlds import make_causal_worlds, CATEGORIES, counterfactual_actions
    from experiments.test_c_causal import TRAIN_ACTIONS, collect_training
    worlds = make_causal_worlds()
    by_cat = {c: [w for w in worlds if w.category == c] for c in CATEGORIES}
    for cat in CATEGORIES:
        w = by_cat[cat][0]
        rid = f"ls_c_{cat}"
        if rid in done:
            continue
        rows, exps = collect_training(w, TRAIN_ACTIONS[cat])
        res = run_synthesis(w, exps, condition="black_box", model_name=MODEL, max_step_num=1,
                            max_llm_calls=3, budget_sec=45, seed=0, run_id=rid, concise_prompt=True)
        rec = {"run_id": rid, "category": cat, "world": w.family, "ok": res.get("ok"), "error": res.get("error"),
               "train_success_flag": res.get("success_flag"), "transit_success_ratio": res.get("transit_success_ratio"),
               "reward_success_ratio": res.get("reward_success_ratio"), "guard": res.get("guard"),
               "elapsed_sec": res.get("elapsed_sec")}
        if res.get("ok"):
            cf = counterfactual_actions(w, n=30, seed=555)
            queries = [[q["state"], q["action"]] for q in cf]
            pred = predict_queries_generic(w.family, w.schema, w.types, w.actions,
                                           res["transit_code"], res["reward_code"], w.mission, queries, timeout=30)
            preds = pred.get("predictions") or []
            emitted = wrong = err = correct = 0
            for q, p in zip(cf, preds):
                if p.get("ok"):
                    emitted += 1
                    if p["state"] == q["next_state"] and abs(p["reward"] - q["reward"]) <= 1e-6 and bool(p["done"]) == bool(q["done"]):
                        correct += 1
                    else:
                        wrong += 1
                else:
                    err += 1
            rec["counterfactual"] = {"requested": len(cf), "emitted": emitted, "correct": correct,
                                     "wrong": wrong, "error": err, "accuracy_pct": pct(correct, emitted),
                                     "coverage_pct": pct(emitted, len(cf))}
            rec["ambiguity_represented"] = False
            rec["transit_code"] = res["transit_code"]
            rec["reward_code"] = res["reward_code"]
            save_trace(f"programs/llm_causal/{rid}.json", {"transit_code": res["transit_code"],
                                                         "reward_code": res["reward_code"]})
        out["runs"].append(rec)
        out["categories"][cat] = {k: v for k, v in rec.items() if k not in ("transit_code", "reward_code")}
        save_stage(name, out)
        print(f"[C] {cat:36s} ok={rec['ok']} train={rec.get('train_success_flag')} cf={rec.get('counterfactual')}", flush=True)
    out["summary"] = {k: {"accuracy_pct": v.get("counterfactual", {}).get("accuracy_pct"),
                          "coverage_pct": v.get("counterfactual", {}).get("coverage_pct"),
                          "contradicts_ambiguity": v.get("counterfactual", {}).get("wrong", 0) > 0}
                      for k, v in out["categories"].items()}
    save_stage(name, out)


def stage_d():
    name = "test_d_llm.json"
    out = load(name, {"model": MODEL, "runs": []})
    done = {r["run_id"] for r in out["runs"]}
    for cid in [next(c for c in SUITE36 if c["family"] == "software_python")["id"], next(c for c in SUITE36 if c["family"] == "distributed_workflow")["id"]]:
        case = next(c for c in SUITE36 if c["id"] == cid)
        rid = f"ls_d_{cid}_refine"
        if rid in done:
            continue
        env = BridgeEnv(case)
        exps, _ = collect_experiences(env, 10, policy="random", seed=int(case["seed"]) + 3)
        # include the omitted-mechanism trigger so partial program is contradicted
        from environments.suite36 import FROZEN_MODULE
        motifs = FROZEN_MODULE.TRIGGERS[case["family"]]
        env2 = BridgeEnv(case)
        obs = env2.observation()
        for a in motifs:
            out_step = env2.step(a)
            st = GenericState(obs, env.family, env.actions, env.mission)
            ns = GenericState(out_step.observation, env.family, env.actions, env.mission)
            exps.append({"state": st, "mission": env.mission, "action": GenericAction(a, env.family),
                         "state_next": ns, "reward": out_step.reward, "done": out_step.done,
                         "accepted": out_step.accepted, "log": out_step.log})
            obs = out_step.observation
        init_code = PARTIAL[case["family"]]
        res = run_synthesis(env, exps, condition="black_box", model_name=MODEL, max_step_num=2,
                            max_llm_calls=4, budget_sec=45, seed=0, run_id=rid, concise_prompt=True,
                            init_transit_code=init_code, init_reward_code={env.mission: init_code})
        rec = {"run_id": rid, "id": case["id"], "family": case["family"], "ok": res.get("ok"),
               "error": res.get("error"), "success_flag": res.get("success_flag"),
               "transit_success_ratio": res.get("transit_success_ratio"),
               "reward_success_ratio": res.get("reward_success_ratio"), "guard": res.get("guard"),
               "elapsed_sec": res.get("elapsed_sec"), "revisions": len(res.get("revisions", [])) if res.get("revisions") else 0}
        if res.get("ok"):
            # heldout includes trigger motif + random continuation
            held = []
            env3 = BridgeEnv(case)
            obs = env3.observation()
            acts = motifs + [env3.actions[1]]
            acts += [env3.actions[i % len(env3.actions)] for i in range(40)]
            for a in acts:
                out_step = env3.step(a)
                held.append({"state": obs, "action": a, "next_state": out_step.observation,
                             "reward": out_step.reward, "done": out_step.done})
                obs = out_step.observation
            ev = evaluate_queries(env3, res["transit_code"], res["reward_code"], held, timeout=45)
            rec["heldout"] = summarize_counts(ev["counts"])
            rec["transit_code"] = res["transit_code"]
            rec["reward_code"] = res["reward_code"]
            save_trace(f"programs/llm_refine/{rid}.json", {"transit_code": res["transit_code"],
                                                         "reward_code": res["reward_code"],
                                                         "revisions": res.get("revisions")})
        out["runs"].append(rec)
        save_stage(name, out)
        print(f"[D] {cid} ok={rec['ok']} train={rec.get('success_flag')} held={rec.get('heldout',{}).get('accepted_accuracy_pct')} "
              f"revisions={rec['revisions']} calls={rec['guard']['calls']}", flush=True)


class TransferEnv:
    def __init__(self, case):
        self.case = case
        self.family = "tr_env_" + case["id"].replace("-", "_")
        self.id = case["id"]
        self.seed = case["seed"]
        self.actions = list(case["actions_tgt"])
        self.mission = case["mission"]
        import environments.suite36 as s36
        s36.SCHEMA[self.family] = list(case["schema"])
        s36.KEY_TYPES[self.family] = dict(case["key_types"])
        s36.MISSION[self.family] = self.mission
        self.state = dict(case["init_tgt"])

    def reset(self, seed=None):
        self.state = dict(self.case["init_tgt"])
        return self.observation()

    def observation(self):
        return dict(self.state)

    def step(self, label):
        a = label.label if isinstance(label, GenericAction) else str(label)
        if a not in self.actions:
            return SimpleNamespace(observation=dict(self.state), reward=float(self.case["reward_tgt"](self.state)),
                                   done=False, accepted=False, log="invalid")
        self.state = self.case["step_tgt"](dict(self.state), a)
        return SimpleNamespace(observation=dict(self.state), reward=float(self.case["reward_tgt"](self.state)),
                               done=False, accepted=True, log="")

    def llm_metadata(self, condition="black_box"):
        return generic_api(self.family, self.actions) + "\n# Task objective: " + self.mission


def stage_g():
    name = "test_g_llm.json"
    out = load(name, {"model": MODEL, "runs": []})
    done = {r["run_id"] for r in out["runs"]}
    from environments.transfer_suite import make_cases
    cases = make_cases()
    selected = [next(c for c in cases if c["transfer_type"] == t and c["seed"] == 20261214 + ti * 100)
                for ti, t in enumerate(["action_rename", "parameter_threshold"])]
    for case in selected:
        for arm in ("scratch", "warm_start"):
            rid = f"ls_g_{case['id']}_{arm}"
            if rid in done:
                continue
            env = TransferEnv(case)
            exps, _ = collect_experiences(env, 10, policy="random", seed=int(case["seed"]) + 3)
            init_t = case["code_src"] if arm == "warm_start" else None
            init_r = {env.mission: case["code_src"]} if arm == "warm_start" else None
            res = run_synthesis(env, exps, condition="black_box", model_name=MODEL, max_step_num=(2 if arm == "warm_start" else 1),
                                max_llm_calls=4, budget_sec=45, seed=0, run_id=rid, concise_prompt=True,
                                init_transit_code=init_t, init_reward_code=init_r)
            rec = {"run_id": rid, "case": case["id"], "transfer_type": case["transfer_type"], "arm": arm,
                   "ok": res.get("ok"), "error": res.get("error"), "train_success_flag": res.get("success_flag"),
                   "guard": res.get("guard"), "elapsed_sec": res.get("elapsed_sec")}
            if res.get("ok"):
                held = []
                state = dict(case["init_tgt"])
                rng = random.Random(int(case["seed"]) + 707)
                for i in range(60):
                    a = rng.choice(case["actions_tgt"])
                    nxt = case["step_tgt"](state, a)
                    held.append({"state": state, "action": a, "next_state": nxt,
                                 "reward": float(case["reward_tgt"](nxt)), "done": False})
                    state = nxt
                ev = predict_queries_generic(env.family, case["schema"], case["key_types"], case["actions_tgt"],
                                             res["transit_code"], res["reward_code"], case["mission"],
                                             [[q["state"], q["action"]] for q in held], timeout=45)
                preds = ev.get("predictions") or []
                correct = emitted = 0
                for q, p in zip(held, preds):
                    if p.get("ok"):
                        emitted += 1
                        if p["state"] == q["next_state"] and abs(p["reward"] - q["reward"]) <= 1e-6:
                            correct += 1
                rec["heldout"] = {"requested": len(held), "emitted": emitted, "correct": correct,
                                  "accuracy_pct": pct(correct, emitted), "coverage_pct": pct(emitted, len(held))}
                rec["transit_code"] = res["transit_code"]
                rec["reward_code"] = res["reward_code"]
                save_trace(f"programs/llm_transfer/{rid}.json", {"transit_code": res["transit_code"],
                                                               "reward_code": res["reward_code"]})
            out["runs"].append(rec)
            save_stage(name, out)
            print(f"[G] {case['id']} {arm} ok={rec['ok']} train={rec.get('train_success_flag')} "
                  f"held={rec.get('heldout')} calls={rec['guard']['calls']} tokens={rec['guard']['tokens']['total_tokens']}", flush=True)


def stage_i():
    name = "test_i_llm.json"
    out = load(name, {"runs": []})
    done = {r["run_id"] for r in out["runs"]}
    case = SUITE36[0]
    for model, arm in [(MODEL_BIG, "7b")]:
        rid = f"ls_i_{case['id']}_{arm}"
        if rid in done:
            continue
        env = BridgeEnv(case)
        exps, _ = collect_experiences(env, 10, policy="random", seed=int(case["seed"]) + 3)
        res = run_synthesis(env, exps, condition="black_box", model_name=model, max_step_num=1,
                            max_llm_calls=3, budget_sec=120, seed=0, run_id=rid, concise_prompt=True)
        rec = {"run_id": rid, "id": case["id"], "model": model, "ok": res.get("ok"), "error": res.get("error"),
               "train_success_flag": res.get("success_flag"), "guard": res.get("guard"),
               "elapsed_sec": res.get("elapsed_sec"), "transit_bytes": res.get("transit_bytes")}
        if res.get("ok"):
            rec["heldout"] = llm_eval_env(env, res["transit_code"], res["reward_code"], 60)
            save_trace(f"programs/llm_model_compare/{rid}.json", {"transit_code": res["transit_code"],
                                                                 "reward_code": res["reward_code"]})
        out["runs"].append(rec)
        save_stage(name, out)
        print(f"[I] {model} ok={rec['ok']} train={rec.get('train_success_flag')} held={rec.get('heldout',{}).get('accepted_accuracy_pct')} "
              f"calls={rec['guard']['calls']} tokens={rec['guard']['tokens']['total_tokens']} t={rec.get('elapsed_sec') and round(rec['elapsed_sec'],1)}", flush=True)


if __name__ == "__main__":
    stages = sys.argv[1:] or ["a", "b", "c", "d", "g", "i"]
    t0 = time.time()
    for st in stages:
        print(f"===== STAGE {st} =====", flush=True)
        {"a": stage_a, "b": stage_b, "c": stage_c, "d": stage_d, "g": stage_g, "i": stage_i}[st]()
        print(f"===== STAGE {st} done at {time.time()-t0:.1f}s =====", flush=True)
