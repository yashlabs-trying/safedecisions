"""Run the frozen Phase 20 controlled benchmark and write raw JSON evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import time
import tracemalloc
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Sequence

from phase17.model import LearnedWorldModel

from phase20.evaluate import (
    evaluate_open_loop,
    evaluate_resynchronized,
    schedule,
    truth_trajectory,
)
from phase20.mechanisms import ConstructionResult, GatedModel, run_construction
from phase20.worlds import ENV_SPECS, get_spec, make_world, manifest

DEFAULT_OUT = Path("reports/phase20-experiment/raw")


def _pct(k: float, n: float):
    return None if not n else round(100.0 * k / n, 4)


def _raw_eval_gate(res: ConstructionResult) -> GatedModel:
    if isinstance(res.model, LearnedWorldModel):
        return GatedModel(res.model, "B", {l: "SURVIVED" for l in res.model.actions})
    return GatedModel(res.model, "B", {})


def run_one(env_id: str, config: str, budget: int, seed: int, env_index: int) -> Dict[str, Any]:
    spec = get_spec(env_id)
    world = make_world(env_id)
    disc_seed = seed + env_index * 17

    tracemalloc.start()
    t_wall0 = time.perf_counter()
    t_cpu0 = time.process_time()
    res = run_construction(config, env_id, world, budget, seed=disc_seed)
    cons_wall = time.perf_counter() - t_wall0
    cons_cpu = time.process_time() - t_cpu0

    # Held-out evaluation schedules are identical for every configuration/budget.
    env_seed = 2026000 + env_index * 101
    sched1 = schedule(env_id, 80, env_seed + 900001)
    sched2 = schedule(env_id, 80, env_seed + 900002)
    sched_ol = schedule(env_id, 80, env_seed + 800001)
    init1, rows1 = truth_trajectory(env_id, sched1)
    init2, rows2 = truth_trajectory(env_id, sched2)
    init_ol, rows_ol = truth_trajectory(env_id, sched_ol)

    t_eval0 = time.perf_counter()
    raw_gate = _raw_eval_gate(res)
    raw1 = evaluate_resynchronized(raw_gate, init1, rows1)
    raw2 = evaluate_resynchronized(raw_gate, init2, rows2)
    g1 = evaluate_resynchronized(res.gate, init1, rows1)
    g2 = evaluate_resynchronized(res.gate, init2, rows2)
    ol = evaluate_open_loop(res.gate, init_ol, rows_ol, horizons=(10, 40, 80))
    eval_wall = time.perf_counter() - t_eval0
    total_wall = time.perf_counter() - t_wall0
    total_cpu = time.process_time() - t_cpu0
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    total_queries = g1["rows"] + g2["rows"]
    emitted = g1["emitted"] + g2["emitted"]
    matched = g1["matched"] + g2["matched"]
    wrong = g1["wrong"] + g2["wrong"]
    accepted_emitted = g1["accepted_emitted"] + g2["accepted_emitted"]
    accepted_wrong = g1["accepted_wrong"] + g2["accepted_wrong"]

    raw_construction_success = bool(
        isinstance(res.model, LearnedWorldModel)
        and res.model_status != "UNKNOWN"
        and not res.unresolved
        and raw1["complete"] and raw2["complete"]
    )
    construction_success = bool(
        raw_construction_success
        and g1["complete"] and g2["complete"]
    )
    usable_coverage = emitted > 0
    all_refusal = bool(total_queries > 0 and emitted == 0)

    # Per-action final learned-model exactness (ungated) versus gated rejection.
    labels = list(world.labels())
    per_action_raw: Dict[str, Dict[str, int]] = {}
    for a, stats in (raw1.get("per_action", {}) | {}).items():
        per_action_raw.setdefault(a, {"total": 0, "emitted": 0, "matched": 0, "wrong": 0})
        for k in ("total", "emitted", "matched", "wrong"):
            per_action_raw[a][k] += int(stats.get(k, 0))
    for a, stats in raw2.get("per_action", {}).items():
        per_action_raw.setdefault(a, {"total": 0, "emitted": 0, "matched": 0, "wrong": 0})
        for k in ("total", "emitted", "matched", "wrong"):
            per_action_raw[a][k] += int(stats.get(k, 0))
    false_rejects: List[str] = []
    incorrect_final_gated: List[str] = []
    if config != "A":
        for label in labels:
            st = per_action_raw.get(label, {"total": 0, "emitted": 0, "matched": 0, "wrong": 0})
            is_raw_exact = bool(st["total"] > 0 and st["emitted"] == st["total"] and st["matched"] == st["total"])
            gated_status = res.rule_status.get(label, "INSUFFICIENT")
            if st["total"] > 0 and gated_status != "SURVIVED":
                if is_raw_exact:
                    false_rejects.append(label)
                else:
                    incorrect_final_gated.append(label)
    contradicted_actions = sorted({c.get("action") for c in res.contradictions if c.get("action")})
    hidden_insufficiency = bool(
        spec["category"] == "hidden_latent" and (
            bool(res.contradictions)
            or res.model_status == "UNKNOWN"
            or any(s != "SURVIVED" for s in res.rule_status.values())
        )
    )

    record: Dict[str, Any] = {
        "id": env_id,
        "category": spec["category"],
        "split": spec["split"],
        "config": config,
        "budget": int(budget),
        "seed": disc_seed,
        "error": res.error,
        "model_status": res.model_status,
        "model_unresolved": res.unresolved,
        "fatal_reason": res.fatal_reason,
        "rule_status": res.rule_status,
        "rule_reasons": res.rule_reasons,
        "contradictions_count": len(res.contradictions),
        "contradicted_actions": contradicted_actions,
        "incorrect_rules_detected": len(contradicted_actions),
        "correct_rules_incorrectly_rejected": false_rejects,
        "incorrect_final_rules_gated": incorrect_final_gated,
        "rule_status_breakdown": {
            s: sum(1 for v in res.rule_status.values() if v == s)
            for s in sorted(set(res.rule_status.values()))
        },
        "hidden_state_discovered": False,
        "hidden_insufficiency_detected": hidden_insufficiency,
        "construction_success": construction_success,
        "raw_construction_success": raw_construction_success,
        "usable_coverage": usable_coverage,
        "all_refusal": all_refusal,
        "held_out": {
            "rows": total_queries,
            "emitted": emitted,
            "matched": matched,
            "wrong": wrong,
            "transition_accuracy_pct": _pct(matched, total_queries),
            "useful_prediction_coverage_pct": _pct(emitted, total_queries),
            "precision_pct": _pct(matched, emitted) if emitted else None,
            "silent_hallucination_pct": _pct(wrong, emitted) if emitted else None,
            "accepted_emitted": accepted_emitted,
            "accepted_wrong": accepted_wrong,
            "accepted_accuracy_pct": _pct(accepted_emitted - accepted_wrong, accepted_emitted) if accepted_emitted else None,
            "correct_prediction_coverage_pct": _pct(matched, total_queries),
            "raw_matched": raw1["matched"] + raw2["matched"],
            "raw_emitted": raw1["emitted"] + raw2["emitted"],
            "raw_transition_accuracy_pct": _pct(raw1["matched"] + raw2["matched"], total_queries),
            "resync_1": g1,
            "resync_2": g2,
        },
        "open_loop": ol,
        "open_loop_horizons": ol["horizons"],
        "discovery_actions": int(res.counters.get("actions", 0)),
        "discovery_observations": int(res.counters.get("observations", 0)),
        "discovery_resets": int(res.counters.get("resets", 0)),
        "discovery_snapshots": int(res.counters.get("snapshots", 0)),
        "discovery_restores": int(res.counters.get("restores", 0)),
        "discovery_metadata_queries": int(res.counters.get("metadata_queries", 0)),
        "stage_actions": res.stage_actions,
        "verification_actions": 240,
        "verification_state_queries": 240,
        "verification_cost_note": "3 independent 80-step evaluation trajectories executed with fresh worlds; excluded from discovery action budget.",
        "rule_count": len(getattr(res.model, "actions", {})) + len(getattr(res.model, "derived_rules", {})),
        "rule_bytes": len(json.dumps(getattr(res.model, "to_rule_json", lambda: {})(), default=str)),
        "cpu_seconds_construction": round(cons_cpu, 6),
        "cpu_seconds_eval": round(eval_wall, 6),
        "cpu_seconds_total": round(total_cpu, 6),
        "wall_seconds_construction": round(cons_wall, 6),
        "wall_seconds_total": round(total_wall, 6),
        "peak_memory_bytes": int(peak),
        "contradictions": res.contradictions[:80],
        "probe_log_tail": res.probe_log[-40:],
        "long_trajectory": res.long_trajectory,
        "learned_rule": getattr(res.model, "to_rule_json", lambda: {"status": res.model_status})(),
    }
    return record


def aggregate(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(records)
    if not n:
        return {"n": 0}
    total_rows = sum(r["held_out"]["rows"] for r in records)
    emitted = sum(r["held_out"]["emitted"] for r in records)
    matched = sum(r["held_out"]["matched"] for r in records)
    wrong = sum(r["held_out"]["wrong"] for r in records)
    acc_emit = sum(r["held_out"]["accepted_emitted"] for r in records)
    acc_wrong = sum(r["held_out"]["accepted_wrong"] for r in records)
    raw_matched = sum(r["held_out"]["raw_matched"] for r in records)
    ol = {"10": {"matched": 0, "rows": 0, "complete": 0},
          "40": {"matched": 0, "rows": 0, "complete": 0},
          "80": {"matched": 0, "rows": 0, "complete": 0}}
    for r in records:
        for h in ("10", "40", "80"):
            hs = r["open_loop_horizons"].get(h)
            if hs:
                ol[h]["matched"] += hs["matched"]
                ol[h]["rows"] += hs["rows"]
                ol[h]["complete"] += int(hs["complete"])
    def mean_field(field: str):
        vals = [r.get(field) for r in records if isinstance(r.get(field), (int, float))]
        return round(sum(vals) / len(vals), 4) if vals else None
    def sum_field(field: str):
        return sum(r.get(field, 0) for r in records if isinstance(r.get(field), (int, float)))
    out = {
        "n": n,
        "construction_success": sum(int(bool(r["construction_success"])) for r in records),
        "construction_success_pct": _pct(sum(int(bool(r["construction_success"])) for r in records), n),
        "raw_construction_success": sum(int(bool(r["raw_construction_success"])) for r in records),
        "raw_construction_success_pct": _pct(sum(int(bool(r["raw_construction_success"])) for r in records), n),
        "usable_coverage_env_pct": _pct(sum(int(bool(r["usable_coverage"])) for r in records), n),
        "all_refusal_envs": sum(int(bool(r["all_refusal"])) for r in records),
        "all_refusal_env_pct": _pct(sum(int(bool(r["all_refusal"])) for r in records), n),
        "hallucinating_envs": sum(int(r["held_out"]["wrong"] > 0) for r in records),
        "hallucinating_env_pct": _pct(sum(int(r["held_out"]["wrong"] > 0) for r in records), n),
        "held_out_rows": total_rows,
        "held_out_emitted": emitted,
        "held_out_matched": matched,
        "held_out_wrong": wrong,
        "held_out_transition_accuracy_pct": _pct(matched, total_rows),
        "raw_transition_accuracy_pct": _pct(raw_matched, total_rows),
        "useful_prediction_coverage_pct": _pct(emitted, total_rows),
        "useful_precision_pct": _pct(matched, emitted) if emitted else None,
        "silent_hallucination_pct": _pct(wrong, emitted) if emitted else None,
        "accepted_coverage_pct": _pct(acc_emit, total_rows),
        "accepted_accuracy_pct": _pct(acc_emit - acc_wrong, acc_emit) if acc_emit else None,
        "correct_prediction_coverage_pct": _pct(matched, total_rows),
        "open_loop": {
            h: {
                "rows": ol[h]["rows"],
                "matched": ol[h]["matched"],
                "transition_accuracy_pct": _pct(ol[h]["matched"], ol[h]["rows"]),
                "complete_envs": ol[h]["complete"],
                "complete_env_pct": _pct(ol[h]["complete"], n),
            } for h in ("10", "40", "80")
        },
        "incorrect_rules_detected_total": sum_field("incorrect_rules_detected"),
        "correct_rules_incorrectly_rejected_total": sum(len(r["correct_rules_incorrectly_rejected"]) for r in records),
        "rules_contradicted_envs": sum(1 for r in records if r["contradictions_count"] > 0),
        "hidden_insufficiency_detected_envs": sum(1 for r in records if r["hidden_insufficiency_detected"]),
        "hidden_state_discovered_total": sum(1 for r in records if r["hidden_state_discovered"]),
        "discovery_actions_total": sum_field("discovery_actions"),
        "discovery_actions_mean": mean_field("discovery_actions"),
        "discovery_observations_mean": mean_field("discovery_observations"),
        "discovery_resets_mean": mean_field("discovery_resets"),
        "discovery_snapshots_mean": mean_field("discovery_snapshots"),
        "discovery_restores_mean": mean_field("discovery_restores"),
        "verification_actions_total": sum_field("verification_actions"),
        "cpu_seconds_total": round(sum_field("cpu_seconds_total"), 4),
        "cpu_seconds_construction_total": round(sum_field("cpu_seconds_construction"), 4),
        "wall_seconds_total": round(sum_field("wall_seconds_total"), 4),
        "peak_memory_bytes_max": max((r.get("peak_memory_bytes", 0) or 0) for r in records),
        "peak_memory_bytes_mean": mean_field("peak_memory_bytes"),
        "errors": sum(1 for r in records if r.get("error")),
    }
    return out


def summarize(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    # Slices used in reports: overall, heldout, dev, by config/budget/category.
    out: Dict[str, Any] = {}
    out["overall"] = aggregate(records)
    out["by_split"] = {
        sp: aggregate([r for r in records if r["split"] == sp]) for sp in ("dev", "holdout")
    }
    out["by_config_budget_split"] = {}
    out["by_config_budget_holdout"] = {}
    out["by_config_budget_dev"] = {}
    for cfg in sorted({r["config"] for r in records}):
        for b in sorted({r["budget"] for r in records}):
            rs = [r for r in records if r["config"] == cfg and r["budget"] == b]
            key = f"{cfg}:{b}"
            out["by_config_budget_split"][key] = aggregate(rs)
            out["by_config_budget_holdout"][key] = aggregate([r for r in rs if r["split"] == "holdout"])
            out["by_config_budget_dev"][key] = aggregate([r for r in rs if r["split"] == "dev"])
    out["by_config_budget_category_split"] = {}
    for cfg in sorted({r["config"] for r in records}):
        for b in sorted({r["budget"] for r in records}):
            for cat in sorted({r["category"] for r in records}):
                for sp in ("dev", "holdout"):
                    rs = [r for r in records if r["config"] == cfg and r["budget"] == b
                          and r["category"] == cat and r["split"] == sp]
                    if rs:
                        out["by_config_budget_category_split"][f"{cfg}:{b}:{cat}:{sp}"] = aggregate(rs)
    out["by_config_budget"] = {}
    for cfg in sorted({r["config"] for r in records}):
        for b in sorted({r["budget"] for r in records}):
            out["by_config_budget"][f"{cfg}:{b}"] = aggregate(
                [r for r in records if r["config"] == cfg and r["budget"] == b])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budgets", default="10,25,50,100")
    ap.add_argument("--configs", default="A,B,C,D")
    ap.add_argument("--splits", default="dev,holdout")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", default=str(DEFAULT_OUT / "phase20_results.json"))
    ap.add_argument("--limit-envs", type=int, default=0)
    ap.add_argument("--ids", default="")
    ap.add_argument("--no-write-manifest", action="store_true")
    args = ap.parse_args()
    budgets = [int(x) for x in args.budgets.split(",") if x.strip()]
    configs = [x.strip() for x in args.configs.split(",") if x.strip()]
    splits = {x.strip() for x in args.splits.split(",") if x.strip()}
    ids = {x.strip() for x in args.ids.split(",") if x.strip()}
    specs = [s for s in ENV_SPECS if s["split"] in splits and (not ids or s["id"] in ids)]
    if args.limit_envs > 0:
        specs = specs[: args.limit_envs]
    records: List[Dict[str, Any]] = []
    t0 = time.perf_counter()
    for spec in specs:
        idx = [s["id"] for s in ENV_SPECS].index(spec["id"])
        for budget in budgets:
            for config in configs:
                r = run_one(spec["id"], config, budget, args.seed, idx)
                records.append(r)
                print(
                    f"{spec['id']} cfg={config} B={budget} success={int(r['construction_success'])} "
                    f"raw={int(r['raw_construction_success'])} cov={r['held_out']['useful_prediction_coverage_pct']} "
                    f"acc={r['held_out']['transition_accuracy_pct']} "
                    f"hall={r['held_out']['silent_hallucination_pct']} "
                    f"ol10={r['open_loop_horizons'].get('10',{}).get('transition_accuracy_pct')} "
                    f"actions={r['discovery_actions']} wall={r['wall_seconds_total']:.2f}s",
                    flush=True,
                )
    elapsed = time.perf_counter() - t0
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "phase20_results_v1",
        "generated_at_unix": time.time(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "seed": args.seed,
        "budgets": budgets,
        "configs": configs,
        "splits": sorted(splits),
        "environment_count": len(specs),
        "environment_ids": [s["id"] for s in specs],
        "elapsed_seconds": elapsed,
        "records": records,
        "summaries": summarize(records),
        "manifest": manifest(),
    }
    out_path.write_text(json.dumps(payload, indent=1, default=str))
    # Preserve a compact index for quick inspection.
    summary_path = out_path.parent / "phase20_summaries.json"
    summary_path.write_text(json.dumps(payload["summaries"], indent=1, default=str))
    print(f"WROTE {out_path} records={len(records)} elapsed={elapsed:.1f}s", flush=True)


if __name__ == "__main__":
    main()
