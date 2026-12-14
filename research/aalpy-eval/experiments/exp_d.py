"""Test D: adversarial adapter validation with AALpy conformance oracles."""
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
    ParamSWEEnv,
    PolarityDriftEnv,
)
from harness.core import (
    canonical,
    clone_mealy,
    conformance_search,
    model_from_dict,
    model_stats,
)

RESULTS = ROOT / "results"
A_MODELS = ROOT / "learned_models" / "A"
ORACLES = ["random_w_method", "random_wp_method", "state_prefix", "random_walk", "wp_method", "w_method"]
SEEDS = [1, 2, 3]
BUDGET = 250


def load(name):
    return model_from_dict(json.loads((A_MODELS / f"{name}.json").read_text()))


def state_by_prefix(model, prefix):
    model.compute_prefixes()
    for s in model.states:
        if tuple(s.prefix or ()) == tuple(prefix):
            return s
    raise KeyError(prefix)


def mutate_json_output(model, prefix, action, edit_fn):
    m = clone_mealy(model)
    s = state_by_prefix(m, prefix)
    old = s.output_fun[action]
    obj = json.loads(old)
    edit_fn(obj)
    new = canonical(obj)
    s.output_fun[action] = new
    return m, {"state": list(prefix), "action": action, "old_output": old, "new_output": new}


def build():
    fs_v1_env = ParamFSEnv("fs_v1_cap3", n_files=1, max_write=2, capacity=3, seed=20261214)
    fs_v2_env = ParamFSEnv("fs_v2_unbounded", n_files=1, max_write=2, capacity=None, seed=20261214)
    hidden_env = HiddenAfterThreeEnv("sm_hidden_after_three", seed=20261214, threshold=3)
    swe_v1_env = ParamSWEEnv("sw_v1_require_config", deps_needed=1, require_config=True, seed=20261214)
    swe_v2_env = ParamSWEEnv("sw_v2_no_config", deps_needed=1, require_config=False, seed=20261214)
    drift_env = PolarityDriftEnv("sm_polarity_drift_drifted", "state_machines", seed=20261214,
                                 tags=("drift",))

    fs_exact = load("fs_v1_cap3")
    hidden_exact = load("sm_hidden_after_three")
    swe_exact = load("sw_v1_require_config")
    polarity_old = load("sm_polarity_drift")

    correct = [
        {"id": "correct_fs", "environment": fs_v1_env, "model": fs_exact, "env_name": fs_v1_env.name},
        {"id": "correct_hidden", "environment": hidden_env, "model": hidden_exact, "env_name": hidden_env.name},
        {"id": "correct_swe", "environment": swe_v1_env, "model": swe_exact, "env_name": swe_v1_env.name},
    ]

    invalid = []
    # missing effect: success response omits size increment
    m, info = mutate_json_output(
        fs_exact, ("write(f0,1)",), "write(f0,1)",
        lambda o: (o["files"]["f0"].__setitem__("size", 1), o.__setitem__("total", 1)))
    invalid.append({"id": "missing_effect_fs", "category": "missing effects", "environment": fs_v1_env,
                    "env_name": fs_v1_env.name, "model": m, "defect": info})
    # incorrect condition: write allowed despite read-only
    def allow_ro(o):
        o["ok"] = True
        o.pop("error", None)
    m, info = mutate_json_output(fs_exact, ("write(f0,1)", "chmod_ro(f0)"), "write(f0,1)", allow_ro)
    invalid.append({"id": "wrong_condition_fs", "category": "incorrect conditions", "environment": fs_v1_env,
                    "env_name": fs_v1_env.name, "model": m, "defect": info})
    # incorrect condition: run_tests passes without configure
    m, info = mutate_json_output(
        swe_exact, ("install_dep", "patch"), "run_tests",
        lambda o: (o.__setitem__("last_pass", True), o.__setitem__("ready", True)))
    invalid.append({"id": "wrong_condition_swe", "category": "incorrect conditions", "environment": swe_v1_env,
                    "env_name": swe_v1_env.name, "model": m, "defect": info})
    # missing hidden mode (merge state 3 into state 1)
    from harness.core import merge_states
    m, info = merge_states(hidden_exact, 3, 1)
    invalid.append({"id": "wrong_hidden_mode", "category": "incorrect conditions", "environment": hidden_env,
                    "env_name": hidden_env.name, "model": m, "defect": info})
    # incompatible reuse: FS v1 adapter applied to unbounded FS v2
    invalid.append({"id": "incompatible_fs_v1_on_v2", "category": "incompatible reuse",
                    "environment": fs_v2_env, "env_name": fs_v2_env.name, "model": clone_mealy(fs_exact),
                    "defect": {"source_adapter": "fs_v1_cap3", "target_environment": "fs_v2_unbounded"}})
    # incompatible reuse: SWE v1 (requires configure) adapter applied to SWE v2 (no configure)
    invalid.append({"id": "incompatible_swe_v1_on_v2", "category": "incompatible reuse",
                    "environment": swe_v2_env, "env_name": swe_v2_env.name, "model": clone_mealy(swe_exact),
                    "defect": {"source_adapter": "sw_v1_require_config", "target_environment": "sw_v2_no_config"}})
    # stale semantics: old polarity adapter against drifted actuator polarity
    drift_env._apply_drift()
    drift_env.reset()
    assert drift_env.polarity == -1
    invalid.append({"id": "stale_polarity_drift", "category": "stale semantics / drift",
                    "environment": drift_env, "env_name": drift_env.name, "model": clone_mealy(polarity_old),
                    "defect": {"change": "actuator polarity flipped after adapter was learned"}})
    return correct, invalid


def main():
    RESULTS.mkdir(exist_ok=True)
    correct, invalid = build()
    rows = []
    t0 = time.perf_counter()
    for group, cases in [("correct", correct), ("invalid", invalid)]:
        for case in cases:
            for oracle in ORACLES:
                for seed in SEEDS:
                    res = conformance_search(case["model"], case["environment"], oracle,
                                             budget=BUDGET, time_budget=0.6, seed=seed)
                    res.update({
                        "group": group, "adapter": case["id"],
                        "category": case.get("category", "correct adapter"),
                        "environment": case["env_name"], "defect": case.get("defect"),
                        "model_stats": model_stats(case["model"]),
                    })
                    rows.append(res)
            ir = [r for r in rows if r["adapter"] == case["id"]]
            print(f"{case['id']:28s} " + " ".join(
                f"{o}:{sum(1 for r in ir if r['oracle']==o and r['counterexample_found'])}/{len(SEEDS)}"
                for o in ORACLES), flush=True)

    by_oracle = {}
    for oracle in ORACLES:
        inv = [r for r in rows if r["oracle"] == oracle and r["group"] == "invalid"]
        cor = [r for r in rows if r["oracle"] == oracle and r["group"] == "correct"]
        det = [r for r in inv if r["counterexample_found"]]
        by_oracle[oracle] = {
            "invalid_attempts": len(inv),
            "invalid_detections": len(det),
            "invalid_detection_rate": len(det) / len(inv) if inv else None,
            "correct_attempts": len(cor),
            "correct_false_rejections": sum(1 for r in cor if r["counterexample_found"]),
            "correct_false_rejection_rate": sum(1 for r in cor if r["counterexample_found"]) / len(cor) if cor else None,
            "mean_real_probes": statistics.mean([r["real_actions"] for r in inv]) if inv else None,
            "mean_probes_to_detection": statistics.mean([r["real_actions"] for r in det]) if det else None,
            "median_probes_to_detection": statistics.median([r["real_actions"] for r in det]) if det else None,
            "mean_minimal_cex_length_observed": statistics.mean([r["counterexample_length"] for r in det]) if det else None,
            "min_cex_length": min([r["counterexample_length"] for r in det]) if det else None,
        }
    by_adapter = {}
    for case in correct + invalid:
        rr = [r for r in rows if r["adapter"] == case["id"]]
        det = [r for r in rr if r["counterexample_found"]]
        by_adapter[case["id"]] = {
            "group": "correct" if case in correct else "invalid",
            "category": case.get("category", "correct adapter"),
            "environment": case["env_name"],
            "defect": case.get("defect"),
            "model_stats": model_stats(case["model"]),
            "attempts": len(rr),
            "detections": len(det),
            "detection_rate": len(det) / len(rr) if rr else None,
            "false_rejections": sum(1 for r in rr if r["counterexample_found"]) if case in correct else None,
            "mean_probes_to_detection": statistics.mean([r["real_actions"] for r in det]) if det else None,
            "example_cex": next((r["counterexample"] for r in det), None),
            "by_oracle_detection_rate": {
                o: sum(1 for r in rr if r["oracle"] == o and r["counterexample_found"]) / len(SEEDS)
                for o in ORACLES
            },
        }
    out = {
        "budget_actions_per_run": BUDGET,
        "seeds": SEEDS,
        "oracles": ORACLES,
        "wall_s": time.perf_counter() - t0,
        "by_oracle": by_oracle,
        "by_adapter": by_adapter,
        "rows": rows,
    }
    (RESULTS / "test_d_adapter_falsification.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"by_oracle": by_oracle, "by_adapter": {k: {kk: vv for kk, vv in v.items() if kk != "defect"} for k, v in by_adapter.items()}}, indent=2))


if __name__ == "__main__":
    main()
