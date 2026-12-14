"""Test K: computational efficiency and economics of learned behavioral models."""
from __future__ import annotations

import json
import random
import resource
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
    ToggleCounterEnv,
)
from harness.core import (
    canonical,
    evaluate_model_on_env,
    model_from_dict,
    model_alphabet,
    model_stats,
    model_to_dict,
    run_active_learning,
)

RESULTS = ROOT / "results"
A_MODELS = ROOT / "learned_models" / "A"


def load(name):
    return model_from_dict(json.loads((A_MODELS / f"{name}.json").read_text()))


def direct_env_benchmark(env, steps=30000, seed=4, episode_len=30):
    rng = random.Random(seed)
    alphabet = env.available_actions()
    env.reset_counters()
    t0 = time.perf_counter()
    wall0 = time.process_time()
    for ep in range(steps // episode_len):
        env.reset()
        for _ in range(episode_len):
            env.step(rng.choice(alphabet))
    wall = time.perf_counter() - t0
    cpu = time.process_time() - wall0
    actual = env.actions_executed
    return {"steps": actual, "resets": env.resets, "wall_s": wall, "cpu_s": cpu,
            "microseconds_per_step": wall / actual * 1e6 if actual else None}


def model_benchmark(model, steps=100000, seed=5):
    rng = random.Random(seed)
    alphabet = model_alphabet(model)
    model.reset_to_initial()
    t0 = time.perf_counter()
    wall0 = time.process_time()
    for _ in range(steps):
        model.step(rng.choice(alphabet))
    wall = time.perf_counter() - t0
    cpu = time.process_time() - wall0
    return {"steps": steps, "wall_s": wall, "cpu_s": cpu,
            "microseconds_per_step": wall / steps * 1e6, "steps_per_second": steps / wall if wall else None}


def main():
    RESULTS.mkdir(exist_ok=True)
    cases = [
        ("sm_toggle_counter", ToggleCounterEnv("k_toggle", "state_machines", seed=20261214)),
        ("sm_hidden_after_three", HiddenAfterThreeEnv("k_hidden", seed=20261214, threshold=3)),
        ("fs_v1_cap3", ParamFSEnv("k_fs", n_files=1, max_write=2, capacity=3, seed=20261214)),
        ("sw_v1_require_config", ParamSWEEnv("k_swe", deps_needed=1, require_config=True, seed=20261214)),
        ("res_v1_cap2", ParamResourceEnv("k_res", cap_per_replica=2, initial_replicas=1, max_replicas=3, seed=20261214)),
    ]
    rows = []
    for name, env in cases:
        model = load(name)
        # fresh learning measurement for CPU/wall
        t0 = time.perf_counter(); cpu0 = time.process_time()
        model2, metrics, qlog, _ = run_active_learning(
            "lstar", env, budget=20000, time_budget=8.0, oracle_kind="state_prefix",
            seed=20261214, max_learning_rounds=40)
        learn_wall = time.perf_counter() - t0
        learn_cpu = time.process_time() - cpu0
        # verification evaluation: 100 episodes x 30 steps = 3000 requested predictions
        t0 = time.perf_counter(); cpu0 = time.process_time()
        ev = evaluate_model_on_env(model2, env, episodes=100, steps=30, seed=701)
        verify_wall = time.perf_counter() - t0
        verify_cpu = time.process_time() - cpu0
        verify_actions = env.actions_executed
        # serialization size
        payload = json.dumps(model_to_dict(model2), sort_keys=True, separators=(",", ":")).encode()
        direct = direct_env_benchmark(env)
        mbench = model_benchmark(model2)
        # break-even predictions: learning + N*model_step < N*direct_step
        t_env = direct["wall_s"] / direct["steps"]
        t_model = mbench["wall_s"] / mbench["steps"]
        breakeven_learn_only = learn_wall / (t_env - t_model) if t_env > t_model else None
        breakeven_with_verify = (learn_wall + verify_wall) / (t_env - t_model) if t_env > t_model else None
        total_wall = learn_wall + verify_wall
        total_cpu = learn_cpu + verify_cpu
        row = {
            "environment": name,
            "learning": {
                "wall_s": learn_wall, "cpu_s": learn_cpu,
                "real_actions": metrics["real_actions"], "real_resets": metrics["real_resets"],
                "queries_learning": metrics["queries_learning"], "cache_saved": metrics["cache_saved"],
                "aborted": metrics["aborted"], "model_stats": metrics["model"],
                "actions_per_second": metrics["real_actions"] / learn_wall if learn_wall else None,
            },
            "verification": {
                "wall_s": verify_wall, "cpu_s": verify_cpu, "real_actions": verify_actions,
                "episodes": 100, "steps_per_episode": 30,
                "accuracy": ev["accuracy"], "retained_correct_predictions": ev["correct"],
            },
            "model_execution": mbench,
            "direct_environment_execution": direct,
            "execution_speedup_env_over_model": (t_env / t_model) if t_model else None,
            "serialized_model_bytes": len(payload),
            "total_cost": {
                "wall_s": total_wall, "cpu_s": total_cpu,
                "real_env_operations": metrics["real_actions"] + verify_actions + direct["steps"],
                "learning_plus_verification_real_actions": metrics["real_actions"] + verify_actions,
                "end_to_end_wall_s_per_verified_prediction": total_wall / 3000,
                "end_to_end_cpu_s_per_verified_prediction": total_cpu / 3000,
                "end_to_end_ops_per_verified_prediction": (metrics["real_actions"] + verify_actions) / 3000,
            },
            "break_even_predictions_learning_only": breakeven_learn_only,
            "break_even_predictions_with_verification": breakeven_with_verify,
            "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        }
        rows.append(row)
        print(f"{name:24s} learn_act={metrics['real_actions']:5d} learn={learn_wall*1000:.2f}ms "
              f"verify_act={verify_actions} env_us={direct['microseconds_per_step']:.2f} "
              f"model_us={mbench['microseconds_per_step']:.2f} breakeven={breakeven_with_verify}", flush=True)

    # Aggregate Test A economics across all 36 runs
    ta = json.loads((RESULTS / "test_a_world_construction.json").read_text())
    groups = {}
    for label, pred in [
        ("all_36", lambda r: True),
        ("completed_or_model_available", lambda r: r["learned_model_available"]),
        ("completed_accurate", lambda r: r["completed"] and r["evaluation"] and r["evaluation"]["accuracy"] >= 0.99),
    ]:
        rs = [r for r in ta["rows"] if pred(r)]
        groups[label] = {
            "n": len(rs),
            "real_actions": sum(r["metrics"]["real_actions"] for r in rs),
            "elapsed_s": sum(r["metrics"]["elapsed_s"] for r in rs),
            "resets": sum(r["metrics"]["real_resets"] for r in rs),
            "queries_learning": sum(r["metrics"]["queries_learning"] for r in rs),
            "median_elapsed_s": sorted(r["metrics"]["elapsed_s"] for r in rs)[len(rs)//2] if rs else None,
            "mean_real_actions": sum(r["metrics"]["real_actions"] for r in rs)/len(rs) if rs else None,
        }
    out = {
        "representative_cases": rows,
        "test_a_all_run_economics": groups,
        "comparison_reference": {
            "safedecisions_phase15_declared_graph_ir": {
                "source": "reports/phase15/FINAL_SCORECARD.md and reports/phase15/COMPUTE_ECONOMICS.md (commit 1da5337)",
                "overall_success": "54/60", "supported_success": "54/54 (adapter-convention family)",
                "wall_s_per_success": 0.2724, "cpu_s_per_success": 0.2350,
                "probes_per_success": 1.33, "physical_operations_per_success": 3.83,
                "model_tokens_per_success": 0, "lowering_total_ms_54": 4.81,
                "unit_graph_ir_mean_serialized_bytes": "approximately 902 (total 48,684 / 54)",
                "limitations": "human adapters supply vocabulary/operations/most effect semantics; not from-scratch automata learning",
            },
            "worldcoder_agent": {
                "status": "concurrent research workspace at /Users/harshvardhansinghshekhawat/worldcoder-research-20261214 had no completed report set at read time (only intermediate test_e_long_horizon.json)",
                "intermediate_exact_open_loop_example": {
                    "horizon": 10000, "errors": 0, "first_error": None,
                    "note": "intermediate file shows a declared-model arm, not an end-to-end learned model cost",
                },
            },
            "schema_agent": {
                "status": "concurrent schema research workspace had no completed report set at read time; results/bridge_episodes.jsonl only",
            },
        },
        "definitions": {
            "end_to_end_cost": "learning + held-out verification (3000 real env predictions) divided by verified predictions; excludes manual interface construction and correction probes",
            "break_even": "N where learn+verify wall cost + N*model_step_time < N*direct_env_step_time",
        },
    }
    (RESULTS / "test_k_economics.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
