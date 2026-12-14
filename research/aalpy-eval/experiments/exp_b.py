"""Test B: minimum real-action data requirements across exploration and learning algorithms."""
from __future__ import annotations

import itertools
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite import (
    HiddenAfterThreeEnv,
    ParamFSEnv,
    ParamDBEnv,
    ParamSWEEnv,
)
from harness.core import (
    EnvSUL,
    canonical,
    evaluate_model_on_env,
    learn_passive_rpni,
    model_stats,
    model_to_dict,
    random_traces,
    run_active_learning,
)

RESULTS = ROOT / "results"
MODELS = ROOT / "learned_models" / "B"
BUDGETS = [0, 1, 5, 10, 20, 50, 100, 500, 1000]


def exhaustive_traces(env, budget_actions):
    """Enumerate all action words breadth-first until the action budget is exhausted."""
    env.reset_counters()
    alphabet = list(env.available_actions())
    traces = []
    used = 0
    for depth in range(1, 8):
        for word in itertools.product(alphabet, repeat=depth):
            if used + depth > budget_actions:
                return traces, used, depth
            env.reset()
            outs = []
            for a in word:
                outs.append(canonical(env.step(a)))
                used += 1
            traces.append({"inputs": list(word), "outputs": outs})
        if len(alphabet) ** (depth + 1) > 200000:
            break
    return traces, used, None


def eval_or_none(model, env):
    if model is None:
        return None
    env2 = None
    return evaluate_model_on_env(model, env, episodes=80, steps=25, seed=301)


def main():
    RESULTS.mkdir(exist_ok=True)
    MODELS.mkdir(parents=True, exist_ok=True)
    envs = [
        HiddenAfterThreeEnv("b_hidden", seed=11, threshold=3),
        ParamFSEnv("b_fs_cap3", n_files=1, max_write=2, capacity=3, seed=11),
        ParamDBEnv("b_db_basic", n_items=1, qty_max=1, trigger=True, transactions=False, seed=11),
        ParamSWEEnv("b_swe_basic", deps_needed=1, require_config=True, seed=11),
    ]
    rows = []
    for env in envs:
        for budget in BUDGETS:
            variants = []
            # --- random exploration + passive RPNI
            t0 = time.perf_counter()
            if budget > 0:
                traces, trace_stats = random_traces(env, budget, seed=700 + budget)
                model, pinfo = learn_passive_rpni(traces)
                ev = eval_or_none(model, env)
                variants.append({
                    "method": "random+RPNI", "budget": budget, "real_actions": trace_stats["actions"],
                    "model_stats": model_stats(model) if model else None,
                    "accuracy": ev["accuracy"] if ev else None,
                    "complete_trajectory_accuracy": ev["complete_trajectory_accuracy"] if ev else None,
                    "elapsed_s": time.perf_counter() - t0, "error": pinfo.get("error"),
                })
            else:
                variants.append({"method": "random+RPNI", "budget": 0, "real_actions": 0,
                                 "model_stats": None, "accuracy": None, "elapsed_s": 0.0})
            # --- exhaustive exploration + passive RPNI
            t0 = time.perf_counter()
            if budget > 0:
                traces, used, stopped_depth = exhaustive_traces(env, budget)
                model, pinfo = learn_passive_rpni(traces)
                ev = eval_or_none(model, env)
                variants.append({
                    "method": "exhaustive+RPNI", "budget": budget, "real_actions": used,
                    "model_stats": model_stats(model) if model else None,
                    "accuracy": ev["accuracy"] if ev else None,
                    "complete_trajectory_accuracy": ev["complete_trajectory_accuracy"] if ev else None,
                    "elapsed_s": time.perf_counter() - t0, "error": pinfo.get("error"),
                })
            else:
                variants.append({"method": "exhaustive+RPNI", "budget": 0, "real_actions": 0,
                                 "model_stats": None, "accuracy": None, "elapsed_s": 0.0})
            # --- active learners (L*, KV, L#)
            for learner, oracle in [("lstar", "state_prefix"), ("kv", "state_prefix"),
                                    ("lsharp", "state_prefix")]:
                t0 = time.perf_counter()
                if budget > 0:
                    model, metrics, qlog, _ = run_active_learning(
                        learner, env, budget=budget, time_budget=2.0,
                        oracle_kind=oracle, seed=900 + budget, max_learning_rounds=15)
                    ev = eval_or_none(model, env)
                    variants.append({
                        "method": learner, "budget": budget,
                        "real_actions": metrics["real_actions"],
                        "resets": metrics["real_resets"],
                        "queries_learning": metrics["queries_learning"],
                        "cache_saved": metrics["cache_saved"],
                        "aborted": metrics["aborted"],
                        "model_stats": metrics["model"],
                        "accuracy": ev["accuracy"] if ev else None,
                        "complete_trajectory_accuracy": ev["complete_trajectory_accuracy"] if ev else None,
                        "elapsed_s": time.perf_counter() - t0,
                    })
                else:
                    variants.append({"method": learner, "budget": 0, "real_actions": 0,
                                     "model_stats": None, "accuracy": None, "elapsed_s": 0.0})
            for v in variants:
                v["environment"] = env.name
                v["recipe"] = "exhaustive" if "exhaustive" in v["method"] else (
                    "random" if "random" in v["method"] else "active")
                rows.append(v)
            accs = {v["method"]: v["accuracy"] for v in variants}
            print(f"{env.name:16s} b={budget:4d} " + " ".join(
                f"{k}={('%.3f' % val) if val is not None else 'NA'}" for k, val in accs.items()), flush=True)

    # derive minimum budgets per env/method/threshold
    summary = {}
    for env in envs:
        er = [r for r in rows if r["environment"] == env.name]
        summary[env.name] = {}
        for method in sorted({r["method"] for r in er}):
            mr = sorted([r for r in er if r["method"] == method], key=lambda r: r["budget"])
            entry = {}
            for thr in [0.90, 0.95, 0.99, 1.0]:
                hit = next((r["budget"] for r in mr if r["accuracy"] is not None and r["accuracy"] >= thr
                            and (thr < 1.0 or r["accuracy"] == 1.0)), None)
                entry[f"min_budget_ge_{int(thr*100)}"] = hit
            entry["best_accuracy"] = max([r["accuracy"] for r in mr if r["accuracy"] is not None], default=None)
            entry["best_model_stats"] = next((r["model_stats"] for r in reversed(mr) if r["model_stats"]), None)
            summary[env.name][method] = entry
    out = {"budgets": BUDGETS, "rows": rows, "summary": summary}
    (RESULTS / "test_b_query_efficiency.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
