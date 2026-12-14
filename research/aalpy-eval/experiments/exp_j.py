"""Test J: scalability and explicit-state explosion across four staged axes."""
from __future__ import annotations

import json
import random
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.scaling_envs import (
    AlphabetEnv,
    BinarySwitchesEnv,
    DependencyDepthEnv,
    StateChainEnv,
)
from harness.core import (
    canonical,
    evaluate_model_on_env,
    model_alphabet,
    model_stats,
    model_to_dict,
    run_active_learning,
)

RESULTS = ROOT / "results"
MODELS = ROOT / "learned_models" / "J"
BUDGET = 30000
TIME = 4.0

AXES = [
    ("state_count", [10, 100, 1000, 10000], lambda v: StateChainEnv(v)),
    ("action_alphabet_size", [2, 8, 32, 128], lambda v: AlphabetEnv(v)),
    ("independent_state_variables", [2, 4, 8, 16, 32], lambda v: BinarySwitchesEnv(v)),
    ("dependency_depth", [1, 5, 10, 50], lambda v: DependencyDepthEnv(v)),
]


def critical_accuracy(model, env, word):
    if model is None:
        return None
    env.reset_counters()
    env.reset(); model.reset_to_initial()
    total = correct = 0
    for a in word:
        true_out = canonical(env.step(a))
        try:
            pred = model.step(a)
        except KeyError:
            pred = None
        total += 1
        correct += int(pred == true_out)
    return correct / total if total else None


def prediction_latency(model, steps=3000, seed=3):
    if model is None:
        return None
    rng = random.Random(seed)
    alphabet = model_alphabet(model)
    model.reset_to_initial()
    t0 = time.perf_counter()
    for _ in range(steps):
        model.step(rng.choice(alphabet))
    elapsed = time.perf_counter() - t0
    return {"steps": steps, "elapsed_s": elapsed, "microseconds_per_step": elapsed / steps * 1e6}


def main():
    RESULTS.mkdir(exist_ok=True)
    MODELS.mkdir(parents=True, exist_ok=True)
    rows = []
    for axis, values, factory in AXES:
        axis_failed = False
        for value in values:
            env = factory(value)
            tracemalloc.start()
            t0 = time.perf_counter()
            model, metrics, qlog, _ = run_active_learning(
                "lstar", env, budget=BUDGET, time_budget=TIME, oracle_kind="state_prefix",
                seed=20261214, max_learning_rounds=30)
            wall = time.perf_counter() - t0
            cur, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            ev = evaluate_model_on_env(model, env, episodes=100, steps=20, seed=901) if model else None
            stats = model_stats(model) if model else None
            row = {
                "axis": axis, "value": value, "environment": env.name,
                "state_space_size": env.state_space_size(),
                "alphabet_size": len(env.available_actions()),
                "learned_states": stats["states"] if stats else None,
                "learned_transitions": stats["transitions"] if stats else None,
                "model_input_complete": stats["input_complete"] if stats else None,
                "aborted": metrics["aborted"], "aborted_after_prior_limit": axis_failed,
                "real_actions": metrics["real_actions"], "real_resets": metrics["real_resets"],
                "queries_learning": metrics["queries_learning"], "cache_saved": metrics["cache_saved"],
                "elapsed_s": wall, "peak_traced_kib": peak / 1024,
                "heldout_accuracy": ev["accuracy"] if ev else None,
                "critical_accuracy": critical_accuracy(model, env, ["request"] + ["poll"] * (value + 2)) if axis == "dependency_depth" else None,
                "acceptance_coverage": ev["acceptance_coverage"] if ev else None,
                "prediction_latency": prediction_latency(model),
                "completed": metrics["aborted"] is None and model is not None,
            }
            if model is not None and (stats and stats["states"] <= 200):
                (MODELS / f"{env.name}.json").write_text(
                    json.dumps(model_to_dict(model), indent=1, sort_keys=True) + "\n")
            rows.append(row)
            if row["aborted"] is not None:
                axis_failed = True
            print(f"{axis:28s} {value:6d} states_learned={row['learned_states']} actions={row['real_actions']:5d} "
                  f"t={wall:.2f}s peak={row['peak_traced_kib']:.0f}KiB aborted={(row['aborted'] or '')[:35]} "
                  f"acc={row['heldout_accuracy']}", flush=True)
    # Secondary dependency-depth condition with longer generic walks (walk length scaled with depth).
    for depth in [1, 5, 10, 50]:
        env = DependencyDepthEnv(depth)
        tracemalloc.start()
        t0 = time.perf_counter()
        model, metrics, qlog, _ = run_active_learning(
            "lstar", env, budget=BUDGET, time_budget=TIME, oracle_kind="state_prefix",
            seed=20261214, max_learning_rounds=30,
            oracle_kwargs={"walks_per_state": 3, "walk_len": max(8, depth + 5)})
        wall = time.perf_counter() - t0
        cur, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        ev = evaluate_model_on_env(model, env, episodes=100, steps=20, seed=902) if model else None
        stats = model_stats(model) if model else None
        row = {
            "axis": "dependency_depth_long_walks", "value": depth, "environment": env.name,
            "state_space_size": env.state_space_size(),
            "alphabet_size": len(env.available_actions()),
            "learned_states": stats["states"] if stats else None,
            "learned_transitions": stats["transitions"] if stats else None,
            "model_input_complete": stats["input_complete"] if stats else None,
            "aborted": metrics["aborted"], "aborted_after_prior_limit": False,
            "real_actions": metrics["real_actions"], "real_resets": metrics["real_resets"],
            "queries_learning": metrics["queries_learning"], "cache_saved": metrics["cache_saved"],
            "elapsed_s": wall, "peak_traced_kib": peak / 1024,
            "heldout_accuracy": ev["accuracy"] if ev else None,
            "critical_accuracy": critical_accuracy(model, env, ["request"] + ["poll"] * (depth + 2)),
            "acceptance_coverage": ev["acceptance_coverage"] if ev else None,
            "prediction_latency": prediction_latency(model),
            "completed": metrics["aborted"] is None and model is not None,
            "oracle_settings": "global long-walk hyperparameter",
        }
        rows.append(row)
        print(f"{'dependency_long_walks':28s} {depth:6d} states_learned={row['learned_states']} actions={row['real_actions']:5d} "
              f"t={wall:.2f}s aborted={(row['aborted'] or '')[:35]} acc={row['heldout_accuracy']} crit={row.get('critical_accuracy')}", flush=True)
    summary = {}
    for axis in [a[0] for a in AXES] + ["dependency_depth_long_walks"]:
        ar = [r for r in rows if r["axis"] == axis]
        summary[axis] = {
            "values_tested": sorted({r["value"] for r in ar}),
            "completed_values": [r["value"] for r in ar if r["completed"]],
            "accurate_ge_0_99_values": [r["value"] for r in ar if r["heldout_accuracy"] is not None and r["heldout_accuracy"] >= 0.99],
            "first_limit_value": next((r["value"] for r in ar if r["aborted"] is not None), None),
            "max_completed_value": max([r["value"] for r in ar if r["completed"]], default=None),
        }
    out = {"budget_actions": BUDGET, "time_budget_s": TIME, "summary": summary, "rows": rows}
    (RESULTS / "test_j_scalability.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
