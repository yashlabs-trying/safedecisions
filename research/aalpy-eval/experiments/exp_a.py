"""Test A: automatic behavioral world construction over the 36-instance suite."""
from __future__ import annotations

import gzip
import json
import resource
import sys
import time
import tracemalloc
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite import build_suite
from harness.core import (
    evaluate_model_on_env,
    model_stats,
    model_to_dict,
    run_active_learning,
    short_distinguishing_length,
)

RESULTS = ROOT / "results"
MODELS = ROOT / "learned_models" / "A"
TRACES = ROOT / "traces"


def main():
    RESULTS.mkdir(exist_ok=True)
    (MODELS).mkdir(parents=True, exist_ok=True)
    (TRACES / "A").mkdir(parents=True, exist_ok=True)
    suite = build_suite()
    rows = []
    t_all = time.perf_counter()
    for env in suite:
        tracemalloc.start()
        model, metrics, qlog, hyps = run_active_learning(
            "lstar", env, budget=20000, time_budget=8.0, oracle_kind="state_prefix",
            seed=20261214, max_learning_rounds=40)
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        ev = None
        dist_len = None
        if model is not None:
            ev = evaluate_model_on_env(model, env, episodes=100, steps=30, seed=101)
            dist_len = short_distinguishing_length(model)
            (MODELS / f"{env.name}.json").write_text(
                json.dumps(model_to_dict(model), indent=1, sort_keys=True) + "\n")
            with gzip.open(TRACES / "A" / f"{env.name}_queries.json.gz", "wt") as f:
                json.dump(qlog, f)
        rows.append({
            "name": env.name,
            "family": env.family,
            "tags": list(env.tags),
            "alphabet_size": len(env.available_actions()),
            "metrics": metrics,
            "peak_traced_kib": peak / 1024,
            "evaluation": ev,
            "shortest_distinguishing_length": dist_len,
            "learned_model_available": model is not None,
            "completed": metrics["aborted"] is None and model is not None,
        })
        print(f"{env.name:36s} actions={len(env.available_actions()):2d} states={metrics['model']['states'] if metrics['model'] else None} "
              f"real={metrics['real_actions']:4d} t={metrics['elapsed_s']:.2f}s aborted={metrics['aborted']} "
              f"acc={ev['accuracy'] if ev else None}", flush=True)
    by_family = {}
    for fam in sorted({r["family"] for r in rows}):
        fr = [r for r in rows if r["family"] == fam]
        by_family[fam] = {
            "n": len(fr),
            "completed": sum(1 for r in fr if r["completed"]),
            "model_available": sum(1 for r in fr if r["learned_model_available"]),
            "exact_or_high_accuracy": sum(1 for r in fr if r["evaluation"] and r["evaluation"]["accuracy"] >= 0.95),
        }
    summary = {
        "suite_size": len(rows),
        "completed": sum(1 for r in rows if r["completed"]),
        "model_available": sum(1 for r in rows if r["learned_model_available"]),
        "accuracy_ge_0_95": sum(1 for r in rows if r["evaluation"] and r["evaluation"]["accuracy"] >= 0.95),
        "accuracy_ge_0_99": sum(1 for r in rows if r["evaluation"] and r["evaluation"]["accuracy"] >= 0.99),
        "by_family": by_family,
        "by_tag": {},
        "total_wall_s": time.perf_counter() - t_all,
        "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "rows": rows,
    }
    tags = sorted({t for r in rows for t in r["tags"]})
    for tag in tags:
        tr = [r for r in rows if tag in r["tags"]]
        summary["by_tag"][tag] = {
            "n": len(tr),
            "completed": sum(1 for r in tr if r["completed"]),
            "accuracy_ge_0_95": sum(1 for r in tr if r["evaluation"] and r["evaluation"]["accuracy"] >= 0.95),
        }
    (RESULTS / "test_a_world_construction.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=2))


if __name__ == "__main__":
    main()
