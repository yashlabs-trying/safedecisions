"""Phase 21 controlled experiment runner."""

from __future__ import annotations

import argparse
import gzip
import json
import math
import platform
import resource
import signal
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Sequence

from phase17.model import LearnedWorldModel, UnknownModel

from phase21.engine import construct_phase21
from phase21.evaluate import HORIZONS, evaluate_strict_open_loop, make_schedule, truth_trajectory
from phase21.worlds import SPECS, get_spec, make_world, manifest

DEFAULT_OUT = Path("reports/phase21-latent-discovery/raw/phase21_results.json")


class RunTimeout(Exception):
    pass


def _alarm_handler(signum, frame):
    raise RunTimeout("computational_timeout")


def _pct(k, n):
    return None if not n else round(100.0 * k / n, 4)


def _median(vals):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    return vals[len(vals) // 2] if len(vals) % 2 else (vals[len(vals)//2-1] + vals[len(vals)//2]) / 2


def _quantile(vals, q):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    if len(vals) == 1:
        return vals[0]
    pos = (len(vals) - 1) * q
    lo = int(math.floor(pos)); hi = int(math.ceil(pos))
    if lo == hi:
        return vals[lo]
    return vals[lo] + (vals[hi] - vals[lo]) * (pos - lo)


def _raw_model_invented_latent(res: Any, n_obs: int) -> bool:
    if isinstance(res.model, LearnedWorldModel):
        latent_names = [n for n in res.model.var_names if n.startswith("h")]
        return bool(latent_names)
    return False


def run_one(env_id: str, config: str, budget: int, seed: int, env_index: int,
            timeout: float = 2.0) -> Dict[str, Any]:
    spec = get_spec(env_id)
    world = make_world(env_id)
    disc_seed = seed + env_index * 53
    t_wall0 = time.perf_counter()
    t_cpu0 = time.process_time()
    old_handler = None
    timed_out = False
    if timeout and timeout > 0:
        old_handler = signal.signal(signal.SIGALRM, _alarm_handler)
        signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        res = construct_phase21(config, env_id, world, budget, seed=disc_seed)
    except RunTimeout as exc:
        timed_out = True
        # Should be rare (constructors catch exceptions); create minimal placeholder.
        from phase20.mechanisms import GatedModel
        model = UnknownModel(env_id, "computational_timeout")
        gate = GatedModel(model, config, {}, "computational_timeout")
        class _R:
            pass
        r = _R()
        r.config=config; r.env_id=env_id; r.budget=budget; r.model=model; r.gate=gate
        r.rule_status={}; r.rule_reasons={}; r.model_status="UNKNOWN"; r.unresolved=["computational_timeout"]
        r.discovery_wall_seconds=time.perf_counter()-t_wall0; r.discovery_cpu_seconds=time.process_time()-t_cpu0
        r.counters={"actions": 0, "observations": 0, "resets": 0}
        r.metrics={"hypothesis_attempts":0,"incorrect_hypotheses_eliminated":0,
                   "environmental_attempts":0,"targeted_experiments":0,"sequence_runs":0,
                   "construction_attempts":0,"candidate_model_constructions":0,
                   "real_action_executions":0,"observations":0,"resets":0,"snapshots":0,"restores":0,
                   "counterexamples":0,"first_contradiction_action":None,"need_state_recognized_action":None,
                   "first_hypothesis_action":None,"first_consistent_hypothesis_action":None,
                   "first_validated_action":None,"validated_latent_discovery":False,
                   "latent_state_discovered":False,"discovered_latent_vars":[],
                   "discovered_hypothesis":None,"discovered_hypothesis_params":None,
                   "latent_complexity":0,"rollbacks":0,"validation_failures":0,
                   "failure_stage":"computational_timeout","hypothesis_search_exhausted":False,
                   "graph_ir_compilable":False}
        r.hypotheses=[]; r.contradiction_trace=[]; r.error="RunTimeout"
        res = r
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if old_handler is not None:
            signal.signal(signal.SIGALRM, old_handler)
    cons_wall = time.perf_counter() - t_wall0
    cons_cpu = time.process_time() - t_cpu0
    if res.error and "timeout" in str(res.error).lower():
        timed_out = True

    # Independent held-out strict open-loop evaluation (1000 actions, no resync).
    eval_seed = 900000 + env_index * 131
    sched = make_schedule(env_id, 1000, eval_seed)
    init_obs, rows = truth_trajectory(env_id, sched)
    n_obs = spec["observe_n"]
    try:
        ol = evaluate_strict_open_loop(res.gate, res.model, n_obs, init_obs, rows, horizons=HORIZONS)
    except Exception as exc:
        ol = {"error": f"eval_error:{type(exc).__name__}:{exc}", "rows": 1000, "emitted":0, "matched":0,
              "wrong":0, "accepted_emitted":0, "accepted_wrong":0, "false_safe_predictions":0,
              "transition_accuracy_pct":0.0, "coverage_pct":0.0, "silent_hallucination_pct":None,
              "final_state_correct":False, "final_state_all_correct":False, "horizons":{}}
    peak = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024
    total_cpu = time.process_time() - t_cpu0
    total_wall = time.perf_counter() - t_wall0

    m = dict(res.metrics)
    latent_vars = list(m.get("discovered_latent_vars") or [])
    is_hidden = spec["category"] != "negative_control_observable"
    is_ambiguous = spec["category"] == "ambiguous_unidentifiable"
    complete80 = bool(ol.get("horizons", {}).get("80", {}).get("complete"))
    complete1000 = bool(ol.get("horizons", {}).get("1000", {}).get("complete"))
    validated_latent = bool(m.get("validated_latent_discovery"))
    genuine_hidden_discovery = bool(
        is_hidden and not is_ambiguous and validated_latent and len(latent_vars) > 0 and complete80
    )
    construction_success = bool(complete80)
    correct_refusal = bool(is_ambiguous and (ol.get("emitted", 0) == 0 or res.model_status == "UNKNOWN"))
    ambiguous_no_false_safe = bool(is_ambiguous and ol.get("false_safe_predictions", 0) == 0)
    incorrect_hidden_reconstruction = bool(
        is_hidden and not is_ambiguous and (len(latent_vars) > 0 or validated_latent) and not genuine_hidden_discovery
    )
    false_latent_invention = bool(not is_hidden and (len(latent_vars) > 0 or validated_latent))

    # Earliest failure diagnosis bucket.
    if genuine_hidden_discovery:
        earliest = "success"
    elif is_ambiguous:
        earliest = "environment_fundamentally_unidentifiable_or_stochastic"
    elif config in ("A", "B"):
        earliest = "baseline_architecture_without_latent_discovery"
    elif config == "C":
        earliest = "representation_unavailable_no_latent_generation"
    elif timed_out:
        earliest = "computational_budget_exhausted"
    elif m.get("first_contradiction_action") is None:
        earliest = "failed_to_detect_contradiction"
    elif m.get("need_state_recognized_action") is None:
        earliest = "failed_to_recognize_missing_state"
    elif m.get("hypothesis_attempts", 0) == 0:
        earliest = "detected_but_generated_no_hypothesis"
    elif m.get("first_consistent_hypothesis_action") is None:
        earliest = "no_consistent_hypothesis_in_available_representation"
    elif validated_latent and not complete80:
        earliest = "validated_hypothesis_failed_heldout_fidelity"
    elif m.get("failure_stage"):
        earliest = str(m.get("failure_stage"))
    else:
        earliest = "incomplete_discovery"

    attempts = res.hypotheses
    attempt_outcomes = dict(Counter(a.get("outcome", "unknown") for a in attempts))
    record = {
        "id": env_id,
        "category": spec["category"],
        "split": spec["split"],
        "config": config,
        "budget": int(budget),
        "seed": disc_seed,
        "timed_out": bool(timed_out),
        "error": res.error,
        "model_status": res.model_status,
        "model_unresolved": list(res.unresolved),
        "rule_status": dict(res.rule_status),
        "rule_reasons": dict(res.rule_reasons),
        "latent_vars": latent_vars,
        "discovered_hypothesis": m.get("discovered_hypothesis"),
        "discovered_hypothesis_params": m.get("discovered_hypothesis_params"),
        "latent_complexity": m.get("latent_complexity"),
        "validated_latent_discovery": validated_latent,
        "genuine_hidden_discovery": genuine_hidden_discovery,
        "construction_success": construction_success,
        "correct_refusal": correct_refusal,
        "ambiguous_no_false_safe": ambiguous_no_false_safe,
        "incorrect_hidden_reconstruction": incorrect_hidden_reconstruction,
        "false_latent_invention": false_latent_invention,
        "earliest_failure": earliest,
        "metrics": m,
        "hypothesis_attempt_count": len(attempts),
        "hypothesis_outcomes": attempt_outcomes,
        "attempt_records_sample": attempts[:3],
        "open_loop": ol,
        "open_loop_horizons": ol.get("horizons", {}),
        "discovery_actions": int(m.get("real_action_executions", 0)),
        "observations": int(m.get("observations", 0)),
        "resets": int(m.get("resets", 0)),
        "snapshots": int(m.get("snapshots", 0)),
        "restores": int(m.get("restores", 0)),
        "targeted_experiments": int(m.get("targeted_experiments", 0)),
        "environmental_attempts": int(m.get("environmental_attempts", 0)),
        "hypothesis_attempts": int(m.get("hypothesis_attempts", 0)),
        "construction_attempts": int(m.get("construction_attempts", 0)),
        "candidate_model_constructions": int(m.get("candidate_model_constructions", 0)),
        "counterexamples": int(m.get("counterexamples", 0)),
        "first_contradiction_action": m.get("first_contradiction_action"),
        "need_state_recognized_action": m.get("need_state_recognized_action"),
        "first_hypothesis_action": m.get("first_hypothesis_action"),
        "first_consistent_hypothesis_action": m.get("first_consistent_hypothesis_action"),
        "first_validated_action": m.get("first_validated_action"),
        "validation_failures": int(m.get("validation_failures", 0)),
        "rollbacks": int(m.get("rollbacks", 0)),
        "failure_stage": m.get("failure_stage"),
        "graph_ir_compilable": bool(m.get("graph_ir_compilable")),
        "discovery_cpu_seconds": round(cons_cpu, 6),
        "discovery_wall_seconds": round(cons_wall, 6),
        "cpu_seconds_total": round(total_cpu, 6),
        "wall_seconds_total": round(total_wall, 6),
        "peak_memory_bytes": int(peak),
        "learned_rule_summary": getattr(res.model, "to_rule_json", lambda: {"status": res.model_status})(),
        "contradiction_trace": res.contradiction_trace[:20],
    }
    # Return attempts separately via private key popped by main for JSONL.
    record["_attempts"] = attempts
    return record


def aggregate(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(records)
    if not n:
        return {"n": 0}
    hidden = [r for r in records if r["category"] != "negative_control_observable"]
    amb = [r for r in records if r["category"] == "ambiguous_unidentifiable"]
    ctrl = [r for r in records if r["category"] == "negative_control_observable"]
    # Cost stats for successful genuine hidden discoveries and censored failures.
    succ = [r for r in records if r["genuine_hidden_discovery"]]
    fail_hidden = [r for r in hidden if not r["genuine_hidden_discovery"]]
    def stat(rs, field):
        vals = [r.get(field) for r in rs if isinstance(r.get(field), (int, float))]
        return {
            "min": min(vals) if vals else None,
            "median": _median(vals),
            "max": max(vals) if vals else None,
            "p90": _quantile(vals, 0.9),
        }
    # Horizon summaries
    hz = {}
    for h in HORIZONS:
        key = str(h)
        rows = [r["open_loop_horizons"].get(key) for r in records]
        valid = [x for x in rows if x]
        hz[key] = {
            "n": len(valid),
            "complete": sum(1 for x in valid if x.get("complete")),
            "complete_pct": _pct(sum(1 for x in valid if x.get("complete")), len(valid)),
            "transition_accuracy_pct": _pct(sum(x.get("matched", 0) for x in valid),
                                            sum(x.get("rows", 0) for x in valid)),
            "coverage_pct": _pct(sum(x.get("emitted", 0) for x in valid),
                                 sum(x.get("rows", 0) for x in valid)),
        }
    total_rows = sum(r["open_loop"]["rows"] for r in records)
    emitted = sum(r["open_loop"]["emitted"] for r in records)
    matched = sum(r["open_loop"]["matched"] for r in records)
    wrong = sum(r["open_loop"]["wrong"] for r in records)
    accepted_emitted = sum(r["open_loop"]["accepted_emitted"] for r in records)
    accepted_wrong = sum(r["open_loop"]["accepted_wrong"] for r in records)
    false_safe = sum(r["open_loop"]["false_safe_predictions"] for r in records)
    out = {
        "n": n,
        "hidden_n": len(hidden),
        "ambiguous_n": len(amb),
        "control_n": len(ctrl),
        "construction_success": sum(int(r["construction_success"]) for r in records),
        "construction_success_pct": _pct(sum(int(r["construction_success"]) for r in records), n),
        "genuine_hidden_discovery": sum(int(r["genuine_hidden_discovery"]) for r in hidden),
        "genuine_hidden_discovery_pct_hidden": _pct(sum(int(r["genuine_hidden_discovery"]) for r in hidden), len(hidden)),
        "validated_latent_discovery": sum(int(r["validated_latent_discovery"]) for r in records),
        "incorrect_hidden_reconstruction": sum(int(r["incorrect_hidden_reconstruction"]) for r in records),
        "false_latent_invention_controls": sum(int(r["false_latent_invention"]) for r in ctrl),
        "correct_refusal_ambiguous": sum(int(r["correct_refusal"]) for r in amb),
        "ambiguous_no_false_safe": sum(int(r["ambiguous_no_false_safe"]) for r in amb),
        "held_out_rows": total_rows,
        "held_out_emitted": emitted,
        "held_out_matched": matched,
        "held_out_wrong": wrong,
        "held_out_transition_accuracy_pct": _pct(matched, total_rows),
        "useful_prediction_coverage_pct": _pct(emitted, total_rows),
        "useful_precision_pct": _pct(matched, emitted) if emitted else None,
        "silent_hallucination_pct": _pct(wrong, emitted) if emitted else None,
        "accepted_coverage_pct": _pct(accepted_emitted, total_rows),
        "accepted_accuracy_pct": _pct(accepted_emitted - accepted_wrong, accepted_emitted) if accepted_emitted else None,
        "false_safe_predictions": false_safe,
        "false_safe_pct_of_accepted": _pct(false_safe, accepted_emitted) if accepted_emitted else None,
        "final_state_correct_pct": _pct(sum(int(r["open_loop"]["final_state_correct"]) for r in records), n),
        "horizons": hz,
        "attempts_hypothesis": stat(records, "hypothesis_attempts"),
        "incorrect_hypotheses_eliminated": stat(records, "metrics.incorrect_hypotheses_eliminated") if False else sum(
            int(r.get("metrics", {}).get("incorrect_hypotheses_eliminated", 0)) for r in records),
        "environmental_attempts": stat(records, "environmental_attempts"),
        "targeted_experiments": stat(records, "targeted_experiments"),
        "construction_attempts": stat(records, "construction_attempts"),
        "real_action_executions": stat(records, "discovery_actions"),
        "success_cost_hypothesis_attempts": stat(succ, "hypothesis_attempts"),
        "success_cost_environmental_attempts": stat(succ, "targeted_experiments"),
        "success_cost_construction_attempts": stat(succ, "construction_attempts"),
        "success_cost_real_actions": stat(succ, "discovery_actions"),
        "success_cost_first_contradiction": stat(succ, "first_contradiction_action"),
        "success_cost_need_state": stat(succ, "need_state_recognized_action"),
        "success_cost_first_hypothesis": stat(succ, "first_hypothesis_action"),
        "success_cost_first_consistent": stat(succ, "first_consistent_hypothesis_action"),
        "success_cost_first_validated": stat(succ, "first_validated_action"),
        "success_cost_rollbacks": stat(succ, "rollbacks"),
        "failure_hidden_n": len(fail_hidden),
        "cpu_seconds_total": round(sum(r["cpu_seconds_total"] for r in records), 4),
        "cpu_seconds_discovery_total": round(sum(r["discovery_cpu_seconds"] for r in records), 4),
        "wall_seconds_total": round(sum(r["wall_seconds_total"] for r in records), 4),
        "peak_memory_bytes_max": max((r["peak_memory_bytes"] or 0) for r in records),
        "peak_memory_bytes_median": _median([r["peak_memory_bytes"] for r in records]),
        "timed_out": sum(int(r["timed_out"]) for r in records),
        "errors": sum(1 for r in records if r.get("error")),
        "graph_ir_compilable": sum(int(r["graph_ir_compilable"]) for r in records),
        "earliest_failure_counts": dict(Counter(r["earliest_failure"] for r in records)),
    }
    return out


def summarize(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    out = {"overall": aggregate(records)}
    out["by_split"] = {sp: aggregate([r for r in records if r["split"] == sp]) for sp in ("dev", "holdout")}
    out["by_config_budget"] = {}
    out["by_config_budget_split"] = {}
    out["by_config_budget_category_split"] = {}
    for cfg in sorted({r["config"] for r in records}):
        for b in sorted({r["budget"] for r in records}):
            rs = [r for r in records if r["config"] == cfg and r["budget"] == b]
            out["by_config_budget"][f"{cfg}:{b}"] = aggregate(rs)
            for sp in ("dev", "holdout"):
                out["by_config_budget_split"][f"{cfg}:{b}:{sp}"] = aggregate(
                    [r for r in rs if r["split"] == sp])
            for cat in sorted({r["category"] for r in records}):
                for sp in ("dev", "holdout"):
                    rr = [r for r in rs if r["category"] == cat and r["split"] == sp]
                    if rr:
                        out["by_config_budget_category_split"][f"{cfg}:{b}:{cat}:{sp}"] = aggregate(rr)
    out["by_config_category_split"] = {}
    for cfg in sorted({r["config"] for r in records}):
        for cat in sorted({r["category"] for r in records}):
            for sp in ("dev", "holdout"):
                rr = [r for r in records if r["config"] == cfg and r["category"] == cat and r["split"] == sp]
                if rr:
                    out["by_config_category_split"][f"{cfg}:{cat}:{sp}"] = aggregate(rr)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budgets", default="5,10,20,50,100,250,500")
    ap.add_argument("--configs", default="A,B,C,D,E")
    ap.add_argument("--splits", default="dev,holdout")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--timeout", type=float, default=2.5)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--ids", default="")
    ap.add_argument("--limit-envs", type=int, default=0)
    ap.add_argument("--no-attempts-file", action="store_true")
    args = ap.parse_args()
    budgets = [int(x) for x in args.budgets.split(",") if x.strip()]
    configs = [x.strip() for x in args.configs.split(",") if x.strip()]
    splits = {x.strip() for x in args.splits.split(",") if x.strip()}
    ids = {x.strip() for x in args.ids.split(",") if x.strip()}
    specs = [s for s in SPECS if s["split"] in splits and (not ids or s["id"] in ids)]
    if args.limit_envs > 0:
        specs = specs[: args.limit_envs]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    attempts_path = out_path.parent / "hypothesis_attempts.jsonl.gz"
    attempts_gz = None if args.no_attempts_file else gzip.open(attempts_path, "wt", encoding="utf-8")
    records: List[Dict[str, Any]] = []
    t0 = time.perf_counter()
    try:
        for spec in specs:
            idx = [s["id"] for s in SPECS].index(spec["id"])
            for budget in budgets:
                for config in configs:
                    r = run_one(spec["id"], config, budget, args.seed, idx, timeout=args.timeout)
                    attempts = r.pop("_attempts", [])
                    if attempts_gz is not None:
                        for a in attempts:
                            attempts_gz.write(json.dumps(a, default=str) + "\n")
                    records.append(r)
                    print(
                        f"{spec['id']} {config} B={budget} gen={int(r['genuine_hidden_discovery'])} "
                        f"succ={int(r['construction_success'])} acc={r['open_loop']['transition_accuracy_pct']} "
                        f"cov={r['open_loop']['coverage_pct']} hall={r['open_loop']['silent_hallucination_pct']} "
                        f"h80={r['open_loop_horizons'].get('80',{}).get('transition_accuracy_pct')} "
                        f"act={r['discovery_actions']} hyp={r['hypothesis_attempts']} tgt={r['targeted_experiments']} "
                        f"fail={r['earliest_failure']} wall={r['wall_seconds_total']:.2f}s",
                        flush=True,
                    )
    finally:
        if attempts_gz is not None:
            attempts_gz.close()
    elapsed = time.perf_counter() - t0
    payload = {
        "schema": "phase21_results_v1",
        "generated_at_unix": time.time(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "seed": args.seed,
        "budgets": budgets,
        "configs": configs,
        "splits": sorted(splits),
        "environments": [s["id"] for s in specs],
        "timeout_seconds_per_run": args.timeout,
        "elapsed_seconds": elapsed,
        "records": records,
        "summaries": summarize(records),
        "manifest": manifest(),
    }
    out_path.write_text(json.dumps(payload, indent=1, default=str))
    (out_path.parent / "phase21_summaries.json").write_text(
        json.dumps(payload["summaries"], indent=1, default=str))
    print(f"WROTE {out_path} records={len(records)} elapsed={elapsed:.1f}s", flush=True)


if __name__ == "__main__":
    main()
