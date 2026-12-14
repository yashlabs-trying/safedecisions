"""Test H: knowledge transfer from previously learned models and cached traces."""
from __future__ import annotations

import gzip
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite import (
    HiddenAfterThreeEnv,
    ParamFSEnv,
    ParamSWEEnv,
)
from harness.core import (
    evaluate_model_on_env,
    model_from_dict,
    model_stats,
    run_active_learning,
)

RESULTS = ROOT / "results"
A_MODELS = ROOT / "learned_models" / "A"
TRACES_A = ROOT / "traces" / "A"


def load_model(name):
    return model_from_dict(json.loads((A_MODELS / f"{name}.json").read_text()))


def load_samples(source_name, target_alphabet, comp_filter=None):
    p = TRACES_A / f"{source_name}_queries.json.gz"
    with gzip.open(p, "rt") as f:
        qlog = json.load(f)
    target_set = set(target_alphabet)
    out = []
    seen = set()
    for rec in qlog:
        word = rec["word"]
        outs = rec["output"]
        if not word or len(word) != len(outs):
            continue
        if any(a not in target_set for a in word):
            continue
        if comp_filter is not None and not all(comp_filter(a) for a in word):
            continue
        key = (tuple(word), tuple(outs))
        if key in seen:
            continue
        seen.add(key)
        out.append({"inputs": list(word), "outputs": list(outs)})
    return out


def main():
    RESULTS.mkdir(exist_ok=True)
    scenarios = []
    fs_env = ParamFSEnv("h_fs_cap5", n_files=1, max_write=2, capacity=5, seed=20261214)
    scenarios.append({
        "name": "fs_cap3_to_cap5", "target_env": fs_env,
        "source_model": "fs_v1_cap3", "source_log": "fs_v1_cap3",
        "change": "numerical capacity parameter 3 -> 5, same action interface",
        "transfer_kind": "compatible_parameter_shift",
        "component_filter": lambda a: a.startswith("chmod_") or a.startswith("delete("),
    })
    swe_env = ParamSWEEnv("h_swe_two_deps", deps_needed=2, require_config=True, seed=20261214)
    scenarios.append({
        "name": "swe_one_dep_to_two_deps", "target_env": swe_env,
        "source_model": "sw_v1_require_config", "source_log": "sw_v1_require_config",
        "change": "dependency count 1 -> 2, same action interface",
        "transfer_kind": "compatible_dependency_scaling",
        "component_filter": lambda a: a in {"patch", "configure", "reset"},
    })
    fs2_env = ParamFSEnv("h_fs_two_files", n_files=2, max_write=1, capacity=4, seed=20261214)
    scenarios.append({
        "name": "fs_one_file_to_two_files", "target_env": fs2_env,
        "source_model": "fs_v1_cap3", "source_log": "fs_v1_cap3",
        "change": "entity/action interface changed (file f1 added; f0 writes restricted)",
        "transfer_kind": "incompatible_action_interface",
        "component_filter": lambda a: a.startswith("chmod_") or a.startswith("delete("),
    })
    hidden7_env = HiddenAfterThreeEnv("h_hidden7", seed=20261214, threshold=7)
    scenarios.append({
        "name": "hidden3_to_hidden7_wrong_prior", "target_env": hidden7_env,
        "source_model": "sm_hidden_after_three", "source_log": "sm_hidden_after_three",
        "change": "hidden threshold 3 -> 7; source knowledge is deliberately stale",
        "transfer_kind": "deliberately_incorrect_prior",
        "component_filter": None,
    })
    swe2_env = ParamSWEEnv("h_swe_no_config", deps_needed=1, require_config=False, seed=20261214)
    scenarios.append({
        "name": "swe_config_to_no_config_wrong_prior", "target_env": swe2_env,
        "source_model": "sw_v1_require_config", "source_log": "sw_v1_require_config",
        "change": "run_tests precondition removed; source knowledge is deliberately wrong",
        "transfer_kind": "deliberately_incorrect_prior",
        "component_filter": lambda a: a in {"patch", "configure", "reset"},
    })

    rows = []
    for sc in scenarios:
        env = sc["target_env"]
        alphabet = env.available_actions()
        source_model = load_model(sc["source_model"])
        # zero-shot source model accuracy on target
        zs = evaluate_model_on_env(source_model, env, episodes=200, steps=30, seed=808)
        samples_all = load_samples(sc["source_log"], alphabet)
        samples_comp = load_samples(sc["source_log"], alphabet, comp_filter=sc["component_filter"]) if sc["component_filter"] else []
        conditions = [
            ("scratch_lstar", "lstar", None, {}),
            ("adaptive_lsharp_reference", "adaptive_lsharp", None, {"references": [source_model]}),
            ("lstar_source_samples", "lstar", samples_all, {}),
        ]
        if sc["component_filter"] is not None:
            conditions.append(("lstar_component_samples", "lstar", samples_comp, {}))
        sc_rows = []
        for cond_name, learner, samples, kwargs in conditions:
            t0 = time.perf_counter()
            model, metrics, qlog, _ = run_active_learning(
                learner, env, budget=20000, time_budget=8.0, oracle_kind="state_prefix",
                seed=20261214, max_learning_rounds=40, samples=samples, learner_kwargs=kwargs)
            ev = evaluate_model_on_env(model, env, episodes=200, steps=30, seed=809) if model else None
            r = {
                "scenario": sc["name"], "transfer_kind": sc["transfer_kind"],
                "condition": cond_name, "learner": learner,
                "samples_available": len(samples) if samples is not None else None,
                "zero_shot_source_accuracy": zs["accuracy"],
                "aborted": metrics["aborted"], "real_actions": metrics["real_actions"],
                "queries_learning": metrics["queries_learning"],
                "steps_learning": metrics["steps_learning"], "cache_saved": metrics["cache_saved"],
                "elapsed_s": metrics["elapsed_s"], "model_stats": metrics["model"],
                "heldout_accuracy": ev["accuracy"] if ev else None,
                "complete_trajectory_accuracy": ev["complete_trajectory_accuracy"] if ev else None,
            }
            sc_rows.append(r)
            rows.append(r)
            print(f"{sc['name']:32s} {cond_name:28s} act={r['real_actions']:5d} "
                  f"q_saved={r['cache_saved']} acc={r['heldout_accuracy']} abort={(r['aborted'] or '')[:50]}", flush=True)
        # compute reductions vs scratch
        scratch = next((r for r in sc_rows if r["condition"] == "scratch_lstar"), None)
        for r in sc_rows:
            if scratch and scratch["real_actions"]:
                r["action_reduction_vs_scratch"] = 1 - r["real_actions"] / scratch["real_actions"]
            if scratch and scratch["elapsed_s"]:
                r["time_reduction_vs_scratch"] = 1 - r["elapsed_s"] / scratch["elapsed_s"]
            if scratch and scratch["heldout_accuracy"] is not None and r["heldout_accuracy"] is not None:
                r["accuracy_delta_vs_scratch"] = r["heldout_accuracy"] - scratch["heldout_accuracy"]
    out = {
        "scenarios": [{k: v for k, v in sc.items() if k not in ("target_env", "component_filter", "source_model")}
                      | {"source_model": sc["source_model"], "target_env": sc["target_env"].name}
                      for sc in scenarios],
        "rows": rows,
        "notes": [
            "Prior acquisition cost is excluded from per-target latency; source learning costs were 826 (fs_v1_cap3), 1114 (sw_v1_require_config), 305 (sm_hidden_after_three) real actions in Test A.",
            "adaptive_lsharp_reference is the native reference-based transfer mechanism; lstar_source_samples uses the native L* samples cache; component reuse is an experimental filtered-sample extension.",
        ],
    }
    (RESULTS / "test_h_transfer.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
