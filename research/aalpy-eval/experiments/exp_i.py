"""Test I: dynamic environments, drift detection, refinement and incremental reuse."""
from __future__ import annotations

import gzip
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite import (
    HiddenAfterThreeEnv,
    ParamFSEnv,
    ParamResourceEnv,
    ParamSWEEnv,
    PolarityDriftEnv,
    ToggleCounterEnv,
)
from harness.core import (
    clone_mealy,
    conformance_search,
    evaluate_model_on_env,
    model_from_dict,
    model_stats,
    run_active_learning,
)

RESULTS = ROOT / "results"
A_MODELS = ROOT / "learned_models" / "A"
ORACLES = ["random_walk", "random_w_method", "state_prefix", "wp_method", "w_method", "random_wp_method"]
SEEDS = [1, 2, 3]
BUDGET = 250


def load(name):
    return model_from_dict(json.loads((A_MODELS / f"{name}.json").read_text()))


def source_cost_map():
    p = ROOT / "results" / "test_a_world_construction.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text())
    return {r["name"]: r["metrics"] for r in d["rows"]}


class OutputDriftEnv(ToggleCounterEnv):
    def __init__(self):
        self.phase2 = True
        super().__init__("drift_new_outputs", "state_machines", seed=20261214)

    def _obs_now(self, last):
        out = {"last": last, "toggle": self.toggle, "count": self.count}
        if self.phase2:
            out["protocol"] = "v2"
        return out


class ActionRemovalFSEnv(ParamFSEnv):
    def __init__(self):
        super().__init__("drift_removed_action", n_files=1, max_write=2, capacity=3, seed=20261214)
        self.actions = tuple(a for a in self.actions if not a.startswith("delete("))

    def _define_actions(self):
        return [a for a in super()._define_actions() if not a.startswith("delete(")]


def build_scenarios():
    scen = []
    drift = PolarityDriftEnv("drift_polarity_flip", "state_machines", seed=20261214)
    drift._apply_drift(); drift.reset()
    scen.append({"id": "polarity_flip", "category": "changed actuator polarity",
                 "source_model": "sm_polarity_drift", "env": drift,
                 "source_env_name": "sm_polarity_drift",
                 "change": "inc/dec polarity flipped after learning (SafeDecisions failed polarity experiment)"})
    scen.append({"id": "hidden_threshold_new_states", "category": "new hidden states",
                 "source_model": "sm_hidden_after_three",
                 "env": HiddenAfterThreeEnv("drift_hidden5", seed=20261214, threshold=5),
                 "source_env_name": "sm_hidden_after_three",
                 "change": "hidden activation threshold 3 -> 5, adding new hidden states"})
    scen.append({"id": "resource_threshold_changed", "category": "changed thresholds",
                 "source_model": "res_v1_cap2",
                 "env": ParamResourceEnv("drift_res_cap3", cap_per_replica=3, initial_replicas=1,
                                         max_replicas=3, seed=20261214),
                 "source_env_name": "res_v1_cap2",
                 "change": "capacity per replica 2 -> 3"})
    scen.append({"id": "additional_precondition", "category": "additional preconditions",
                 "source_model": "sw_v2_no_config",
                 "env": ParamSWEEnv("drift_swe_require_config", deps_needed=1, require_config=True, seed=20261214),
                 "source_env_name": "sw_v2_no_config",
                 "change": "run_tests now requires configure (precondition added)"})
    scen.append({"id": "new_outputs", "category": "new outputs",
                 "source_model": "sm_toggle_counter", "env": OutputDriftEnv(),
                 "source_env_name": "sm_toggle_counter",
                 "change": "observations now include a new protocol field"})
    scen.append({"id": "removed_action", "category": "removed actions",
                 "source_model": "fs_v1_cap3", "env": ActionRemovalFSEnv(),
                 "source_env_name": "fs_v1_cap3",
                 "change": "delete(f0) removed from available action interface"})
    scen.append({"id": "modified_transition_effect", "category": "modified transitions",
                 "source_model": "fs_v1_cap3",
                 "env": ParamFSEnv("drift_fs_ro_default", n_files=1, max_write=2, capacity=3,
                                   default_writable=False, seed=20261214),
                 "source_env_name": "fs_v1_cap3",
                 "change": "new files are created read-only instead of writable"})
    return scen


def main():
    RESULTS.mkdir(exist_ok=True)
    costs = source_cost_map()
    scenarios = build_scenarios()
    out_rows = []
    for sc in scenarios:
        env = sc["env"]
        model = load(sc["source_model"])
        # 1) model accuracy on changed environment
        ev_before = evaluate_model_on_env(model, env, episodes=200, steps=30, seed=606)
        # 2) conformance detection under equal budget
        conf_rows = []
        for oracle in ORACLES:
            for seed in SEEDS:
                r = conformance_search(model, env, oracle, budget=BUDGET, time_budget=0.6, seed=seed)
                conf_rows.append(r)
        det = [r for r in conf_rows if r["counterexample_found"]]
        interface_mismatch = sorted(set(model.get_input_alphabet()) - set(env.available_actions()))
        interface_missing = sorted(set(env.available_actions()) - set(model.get_input_alphabet()))
        # 3) relearn from scratch
        scratch_model, scratch_metrics, _, _ = run_active_learning(
            "lstar", env, budget=15000, time_budget=7.0, oracle_kind="state_prefix",
            seed=20261214, max_learning_rounds=40)
        scratch_ev = evaluate_model_on_env(scratch_model, env, episodes=200, steps=30, seed=607) if scratch_model else None
        # 4) incremental-style reuse: adaptive L# with old model as reference
        ref_model, ref_metrics, _, _ = run_active_learning(
            "adaptive_lsharp", env, budget=15000, time_budget=7.0, oracle_kind="state_prefix",
            seed=20261214, max_learning_rounds=40, learner_kwargs={"references": [model]})
        ref_ev = evaluate_model_on_env(ref_model, env, episodes=200, steps=30, seed=608) if ref_model else None
        row = {
            "id": sc["id"], "category": sc["category"], "change": sc["change"],
            "source_model": sc["source_model"], "source_model_stats": model_stats(model),
            "source_learning_real_actions": (costs.get(sc["source_env_name"]) or {}).get("real_actions"),
            "source_model_accuracy_on_changed_env": ev_before["accuracy"],
            "source_complete_trajectory_accuracy_on_changed_env": ev_before["complete_trajectory_accuracy"],
            "interface_removed_from_env": interface_mismatch,
            "interface_added_to_env": interface_missing,
            "interface_mismatch_detected": bool(interface_mismatch or interface_missing),
            "conformance": {
                "attempts": len(conf_rows), "detections": len(det),
                "detection_rate": len(det) / len(conf_rows) if conf_rows else None,
                "mean_actions_to_cex": statistics.mean([r["real_actions"] for r in det]) if det else None,
                "median_actions_to_cex": statistics.median([r["real_actions"] for r in det]) if det else None,
                "mean_cex_length": statistics.mean([r["counterexample_length"] for r in det]) if det else None,
                "min_cex_length": min([r["counterexample_length"] for r in det]) if det else None,
                "example_cex": next((r["counterexample"] for r in det), None),
                "by_oracle": {o: sum(1 for r in conf_rows if r["oracle"] == o and r["counterexample_found"]) / len(SEEDS)
                              for o in ORACLES},
                "aborted_counts": {str(k): sum(1 for r in conf_rows if r["aborted"] == k)
                                   for k in sorted({r["aborted"] for r in conf_rows if r["aborted"]})},
            },
            "relearn_from_scratch": {
                "real_actions": scratch_metrics["real_actions"], "aborted": scratch_metrics["aborted"],
                "elapsed_s": scratch_metrics["elapsed_s"], "model_stats": scratch_metrics["model"],
                "heldout_accuracy": scratch_ev["accuracy"] if scratch_ev else None,
                "queries_learning": scratch_metrics["queries_learning"],
            },
            "adaptive_reference_reuse": {
                "real_actions": ref_metrics["real_actions"], "aborted": ref_metrics["aborted"],
                "elapsed_s": ref_metrics["elapsed_s"], "model_stats": ref_metrics["model"],
                "heldout_accuracy": ref_ev["accuracy"] if ref_ev else None,
                "queries_learning": ref_metrics["queries_learning"],
            },
        }
        if scratch_metrics["real_actions"] and ref_metrics["real_actions"] is not None:
            row["adaptive_action_reduction_vs_scratch"] = 1 - ref_metrics["real_actions"] / scratch_metrics["real_actions"]
        if row["source_learning_real_actions"] and scratch_metrics["real_actions"]:
            row["relearn_vs_original_action_ratio"] = scratch_metrics["real_actions"] / row["source_learning_real_actions"]
        out_rows.append(row)
        print(f"{sc['id']:28s} acc_before={ev_before['accuracy']:.3f} det={row['conformance']['detection_rate']:.2f} "
              f"cex_act={row['conformance']['mean_actions_to_cex']} scratch_act={scratch_metrics['real_actions']} "
              f"ref_act={ref_metrics['real_actions']} ref_abort={(ref_metrics['aborted'] or '')[:40]} "
              f"ref_acc={ref_ev['accuracy'] if ref_ev else None} iface={interface_mismatch}", flush=True)

    # naive cached-observation reuse under drift (polarity flip)
    polarity = next(s for s in scenarios if s["id"] == "polarity_flip")
    with gzip.open(ROOT / "traces" / "A" / "sm_polarity_drift_queries.json.gz", "rt") as f:
        qlog = json.load(f)
    samples = [{"inputs": r["word"], "outputs": r["output"]} for r in qlog]
    stale_model, stale_metrics, _, _ = run_active_learning(
        "lstar", polarity["env"], budget=5000, time_budget=5.0, oracle_kind="state_prefix",
        seed=20261214, max_learning_rounds=30, samples=samples)
    stale_ev = evaluate_model_on_env(stale_model, polarity["env"], episodes=100, steps=30, seed=609) if stale_model else None
    out = {
        "budget_actions_per_run": BUDGET, "seeds": SEEDS, "oracles": ORACLES,
        "rows": out_rows,
        "stale_sample_reuse_under_polarity_drift": {
            "samples": len(samples), "real_actions": stale_metrics["real_actions"],
            "aborted": stale_metrics["aborted"], "heldout_accuracy": stale_ev["accuracy"] if stale_ev else None,
            "model_stats": stale_metrics["model"],
        },
        "notes": [
            "AALpy has no native incremental model-update/drift-adaptation algorithm; adaptive L# with the old model as a reference is the closest native transfer mechanism and was used as the incremental-style condition.",
            "Removed actions are invisible to AALpy equivalence oracles because the oracle alphabet is derived from the current SUL; only explicit interface comparison detects them.",
        ],
    }
    (RESULTS / "test_i_drift.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
