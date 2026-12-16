"""Reproduce Spatial IR Level-C discovery and hidden-state diagnostics (read-only, vendored actual code)."""
from __future__ import annotations
import json, time
from pathlib import Path
from phase25.vendor.spatial_ir import worlds, discovery_eval, hidden_state

BUDGETS = [100, 1000]
out = {"schema": "phase25_spatial_reproduction_v1", "source_commit": "b558f3f",
       "budgets": BUDGETS, "runs": [], "by_budget": {}, "hidden_state": None}
t0 = time.perf_counter()
for env in worlds.ENVS:
    for b in BUDGETS:
        r = discovery_eval.evaluate_env(env, b)
        # keep result compact but preserve equations/outcome/errors
        out["runs"].append({k: r[k] for k in ("env_id", "category", "split", "budget", "task_type",
                                              "expected_representable", "expected_unsupported", "status",
                                              "outcome", "max_heldout_relative_error", "mean_heldout_relative_error",
                                              "library", "expanded", "validation_nrmse", "failure_reasons",
                                              "equations", "discovery_elapsed_s", "data")})
for b in BUDGETS:
    rs = [r for r in out["runs"] if r["budget"] == b]
    def cnt(k): return sum(1 for r in rs if r["outcome"] == k)
    out["by_budget"][str(b)] = {"n": len(rs), "discovered_within_tolerance": cnt("discovered_within_tolerance"),
                                "wrong_supported_model": cnt("wrong_supported_model"),
                                "false_refusal": cnt("false_refusal"), "correct_refusal": cnt("correct_refusal"),
                                "unexpected_accurate_model": cnt("unexpected_accurate_model"),
                                "silent_wrong_model": cnt("silent_wrong_model"),
                                "supported": sum(1 for r in rs if r["status"] == "SUPPORTED"),
                                "expected_representable_success": sum(1 for r in rs if r["outcome"] == "discovered_within_tolerance" and r["expected_representable"]),
                                "expected_representable_n": sum(1 for r in rs if r["expected_representable"])}
try:
    out["hidden_state"] = hidden_state.evaluate_hidden_environments(1000)
except Exception as exc:
    out["hidden_state"] = {"error": f"{type(exc).__name__}: {exc}"}
out["elapsed_seconds"] = round(time.perf_counter() - t0, 2)
out["note"] = "Uses actual Spatial IR discovery/eval/hidden_state code copied from b558f3f; synthetic Level-C only; not directly comparable to discrete Phase24 budgets."
Path("reports/phase25-unified-mathematical-engine/raw/group2_spatial_reproduction.json").write_text(json.dumps(out, indent=1, default=str))
print(json.dumps({"by_budget": out["by_budget"], "elapsed": out["elapsed_seconds"], "hidden": str(out["hidden_state"])[:500]}, indent=2))
