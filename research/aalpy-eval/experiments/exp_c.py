"""Test C: aggressive counterexample discovery with misleading hypotheses."""
from __future__ import annotations

import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite import (
    HiddenAfterThreeEnv,
    ParamFSEnv,
    ParamQueueEnv,
    ParamResourceEnv,
    ParamSWEEnv,
)
from harness.core import (
    clone_mealy,
    conformance_search,
    evaluate_model_on_env,
    merge_states,
    model_from_dict,
    model_stats,
)

RESULTS = ROOT / "results"
A_MODELS = ROOT / "learned_models" / "A"

ORACLES = [
    "random_walk", "random_word", "w_method", "wp_method",
    "random_w_method", "random_wp_method", "state_prefix",
    "transition_focus", "cache_based", "breadth_first", "pac", "kway",
]


def load(name):
    return model_from_dict(json.loads((A_MODELS / f"{name}.json").read_text()))


def state_by_prefix(model, prefix):
    model.compute_prefixes()
    for s in model.states:
        if tuple(s.prefix or ()) == tuple(prefix):
            return s
    raise KeyError(f"no state with prefix {prefix}")


def mutate_output(model, prefix, action, transform):
    m = clone_mealy(model)
    s = state_by_prefix(m, prefix)
    if action not in s.output_fun:
        raise KeyError(action)
    old = s.output_fun[action]
    new = transform(old)
    s.output_fun[action] = new
    return m, {"state_prefix": list(prefix), "action": action, "old_output": old[:160], "new_output": new[:160]}


def mutate_transition(model, prefix, action, target_prefix):
    m = clone_mealy(model)
    s = state_by_prefix(m, prefix)
    target = state_by_prefix(m, target_prefix)
    old_target = s.transitions[action]
    s.transitions[action] = target
    return m, {"state_prefix": list(prefix), "action": action,
               "old_target": tuple(old_target.prefix or ()),
               "new_target": tuple(target.prefix or ())}


def build_scenarios():
    scen = []

    fs = ParamFSEnv("fs_v1_cap3", n_files=1, max_write=2, capacity=3, seed=20261214)
    exact = load("fs_v1_cap3")
    m, info = mutate_output(exact, ("write(f0,1)",), "write(f0,1)", lambda o: o.replace('"ok":true', '"ok":false'))
    scen.append({"id": "fs_wrong_actuator", "category": "incorrect actuator behavior",
                 "env_name": "fs_v1_cap3", "defect": info, "model": m})
    m, info = mutate_output(exact, ("write(f0,1)", "chmod_ro(f0)"), "write(f0,1)",
                            lambda o: o.replace('"ok":false', '"ok":true'))
    scen.append({"id": "fs_missing_precondition", "category": "missing preconditions",
                 "env_name": "fs_v1_cap3", "defect": info, "model": m})
    m, info = mutate_transition(exact, ("write(f0,1)",), "delete(f0)", ("write(f0,1)",))
    scen.append({"id": "fs_wrong_transition", "category": "incorrect state transitions",
                 "env_name": "fs_v1_cap3", "defect": info, "model": m})

    hidden = HiddenAfterThreeEnv("sm_hidden_after_three", seed=20261214, threshold=3)
    exact_h = load("sm_hidden_after_three")
    m, info = merge_states(exact_h, 3, 1)
    scen.append({"id": "hidden_missing_mode", "category": "missing hidden modes",
                 "env_name": "sm_hidden_after_three", "defect": info, "model": m})
    m, info = merge_states(exact_h, 2, 1)
    scen.append({"id": "hidden_wrong_threshold", "category": "incorrect thresholds",
                 "env_name": "sm_hidden_after_three", "defect": info, "model": m})

    dist = ParamQueueEnv("dist_v3_delay3_hidden", delay=3, queue_cap=2, done_mod=4,
                         hide_cooldown=True, seed=20261214)
    exact_d = load("dist_v3_delay3_hidden")
    # The learned hypothesis already aliases the unobserved cooldown states; use it directly.
    scen.append({"id": "dist_unmodeled_delay", "category": "unmodeled delayed effects",
                 "env_name": "dist_v3_delay3_hidden",
                 "defect": {"note": "learned under hidden cooldown; cooldown state not represented"},
                 "model": clone_mealy(exact_d)})

    swe = ParamSWEEnv("sw_v1_require_config", deps_needed=1, require_config=True, seed=20261214)
    exact_s = load("sw_v1_require_config")
    m, info = mutate_output(exact_s, ("configure", "install_dep", "patch"), "run_tests",
                            lambda o: o.replace('"last_pass":true', '"last_pass":false'))
    scen.append({"id": "sw_wrong_terminal", "category": "incorrect terminal behavior",
                 "env_name": "sw_v1_require_config", "defect": info, "model": m})

    res = ParamResourceEnv("res_v1_cap2", cap_per_replica=2, initial_replicas=1, max_replicas=3, seed=20261214)
    exact_r = load("res_v1_cap2")
    m, info = merge_states(exact_r, 29, 0)
    scen.append({"id": "res_wrong_threshold", "category": "incorrect thresholds",
                 "env_name": "res_v1_cap2", "defect": info, "model": m})
    return scen, {"fs_v1_cap3": (fs, exact), "sm_hidden_after_three": (hidden, exact_h),
                  "dist_v3_delay3_hidden": (dist, exact_d),
                  "sw_v1_require_config": (swe, exact_s), "res_v1_cap2": (res, exact_r)}


def main():
    RESULTS.mkdir(exist_ok=True)
    scenarios, env_pool = build_scenarios()
    rows = []
    t0 = time.perf_counter()
    budget = 250
    seeds = [1, 2, 3]
    for sc in scenarios:
        env, _ = env_pool[sc["env_name"]]
        # independent error rate of this misleading hypothesis on held-out episodes
        ev = evaluate_model_on_env(sc["model"], env, episodes=150, steps=30, seed=777)
        sc["misleading_model_error_rate"] = 1.0 - (ev["accuracy"] or 0.0)
        sc["misleading_model_stats"] = model_stats(sc["model"])
        for oracle in ORACLES:
            for seed in seeds:
                res = conformance_search(sc["model"], env, oracle, budget=budget,
                                         time_budget=0.6, seed=seed)
                res.update({"scenario": sc["id"], "category": sc["category"],
                            "environment": sc["env_name"], "defect": sc["defect"]})
                rows.append(res)
            print(f"{sc['id']:26s} {oracle:18s} " + " ".join(
                f"{'Y' if r['counterexample_found'] else 'n'}({r['real_actions']},{r['counterexample_length']})"
                for r in rows[-len(seeds):]), flush=True)

    # correct-adapter false-rejection checks
    false_rejection = []
    for env_name in ["fs_v1_cap3", "sm_hidden_after_three"]:
        env, exact = env_pool[env_name]
        for oracle in ORACLES:
            for seed in seeds:
                res = conformance_search(exact, env, oracle, budget=budget, time_budget=0.6, seed=seed)
                res.update({"environment": env_name})
                false_rejection.append(res)

    summary = defaultdict(dict)
    for oracle in ORACLES:
        rr = [r for r in rows if r["oracle"] == oracle]
        det = [r for r in rr if r["counterexample_found"]]
        summary[oracle] = {
            "attempts": len(rr),
            "detections": len(det),
            "detection_rate": len(det) / len(rr) if rr else None,
            "mean_actions_to_cex": statistics.mean([r["real_actions"] for r in det]) if det else None,
            "median_actions_to_cex": statistics.median([r["real_actions"] for r in det]) if det else None,
            "mean_cex_length": statistics.mean([r["counterexample_length"] for r in det]) if det else None,
            "min_cex_length": min([r["counterexample_length"] for r in det]) if det else None,
            "mean_elapsed_s": statistics.mean([r["elapsed_s"] for r in rr]) if rr else None,
            "aborted_counts": {k: sum(1 for r in rr if r["aborted"] == k)
                               for k in sorted({str(r["aborted"]) for r in rr if r["aborted"]})},
        }
    scenario_summary = {}
    for sc in scenarios:
        sr = [r for r in rows if r["scenario"] == sc["id"]]
        per_oracle = {}
        for oracle in ORACLES:
            orr = [r for r in sr if r["oracle"] == oracle]
            per_oracle[oracle] = {
                "detection_rate": sum(1 for r in orr if r["counterexample_found"]) / len(orr),
                "mean_actions": statistics.mean([r["real_actions"] for r in orr if r["counterexample_found"]]) if any(r["counterexample_found"] for r in orr) else None,
                "mean_cex_length": statistics.mean([r["counterexample_length"] for r in orr if r["counterexample_found"]]) if any(r["counterexample_found"] for r in orr) else None,
                "example_cex": next((r["counterexample"] for r in orr if r["counterexample_found"]), None),
            }
        scenario_summary[sc["id"]] = {
            "category": sc["category"], "environment": sc["env_name"],
            "model_error_rate_on_heldout": sc["misleading_model_error_rate"],
            "model_stats": sc["misleading_model_stats"],
            "defect": sc["defect"], "by_oracle": per_oracle,
        }
    false_rej_summary = {
        "attempts": len(false_rejection),
        "false_rejections": sum(1 for r in false_rejection if r["counterexample_found"]),
        "aborted": sum(1 for r in false_rejection if r["aborted"]),
        "rows": false_rejection,
    }
    out = {
        "budget_actions_per_run": budget,
        "seeds": seeds,
        "oracles_tested": ORACLES,
        "overall_wall_s": time.perf_counter() - t0,
        "by_oracle": dict(summary),
        "by_scenario": scenario_summary,
        "false_rejection_of_correct_models": false_rej_summary,
        "rows": rows,
    }
    (RESULTS / "test_c_counterexample_engine.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"by_oracle": summary, "false_rejection": {k: v for k, v in false_rej_summary.items() if k != "rows"}}, indent=2))


if __name__ == "__main__":
    main()
