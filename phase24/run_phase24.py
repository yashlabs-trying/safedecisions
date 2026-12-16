"""Phase 24 sealed benchmark + audit/evaluation runner.

Strict open-loop evaluation uses only model initial state and predictions after
construction; no ground truth injection, resync or evaluation-time learning.
"""
from __future__ import annotations
import argparse, json, math, random, signal, time, resource
from pathlib import Path
from collections import Counter

from phase21.evaluate import evaluate_strict_open_loop
from phase20.mechanisms import GatedModel
from phase17.model import UnknownModel
from phase24.engine24 import construct_phase24, Phase24Constructor
from phase24 import sealed_worlds24 as Q
from phase24.memory import PersistentMechanismMemory

HORIZONS = (10, 20, 40, 80, 100, 250, 500, 1000)

class Timeout(BaseException): pass
def _h(sig, frame): raise Timeout("timeout")

def suite_info(name="sealed24"):
    if name != "sealed24":
        raise ValueError(name)
    return Q.SPECS, lambda eid: Q.make_world(eid), Q.manifest()


def _values_used_by_latent(rule_summary, latent_vars):
    if not latent_vars:
        return False
    text = json.dumps(rule_summary, default=str)
    # exact token match to variable names
    import re
    for v in latent_vars:
        if re.search(r"(?<![A-Za-z0-9_])" + re.escape(str(v)) + r"(?![A-Za-z0-9_])", text):
            return True
    return False


def _make_schedule(world, length, seed):
    rng = random.Random(seed); labels = list(world.labels())
    return [rng.choice(labels) for _ in range(length)]


def _trajectory(world, schedule):
    full = world.initial(); initial_obs = tuple(world.observe_state(full)); rows = []
    for lab in schedule:
        ns, ok = world.try_step(full, lab)
        if ok: full = tuple(ns)
        rows.append({"action": lab, "accepted": bool(ok), "state": list(world.observe_state(full)),
                     "reward": world.reward(full), "terminated": bool(world.terminated(full)),
                     "invariants": [bool(x) for x in world.invariants(full)]})
    return initial_obs, rows


def _eval_sequence(gate, model, world, schedule, timeout=0.8):
    init, rows = _trajectory(world, schedule)
    old = signal.signal(signal.SIGALRM, _h)
    signal.setitimer(signal.ITIMER_REAL, timeout)
    obs_len = len(rows[0]["state"]) if rows else len(init)
    try:
        ol = evaluate_strict_open_loop(gate, model, obs_len, init, rows, horizons=HORIZONS)
    except Timeout:
        hs = {str(h): {"rows": h, "matched": 0, "emitted": 0, "transition_accuracy_pct": 0.0,
                       "coverage_pct": 0.0, "complete": False} for h in HORIZONS if h <= len(rows)}
        ol = {"error": "evaluation_timeout", "rows": len(rows), "emitted": 0, "matched": 0, "wrong": 0,
              "accepted_emitted": 0, "accepted_wrong": 0, "false_safe_predictions": 0,
              "transition_accuracy_pct": 0.0, "coverage_pct": 0.0,
              "silent_hallucination_pct": None, "horizons": hs}
    except Exception as exc:
        hs = {str(h): {"rows": h, "matched": 0, "emitted": 0, "transition_accuracy_pct": 0.0,
                       "coverage_pct": 0.0, "complete": False} for h in HORIZONS if h <= len(rows)}
        ol = {"error": str(exc), "rows": len(rows), "emitted": 0, "matched": 0, "wrong": 0,
              "accepted_emitted": 0, "accepted_wrong": 0, "false_safe_predictions": 0,
              "transition_accuracy_pct": 0.0, "coverage_pct": 0.0,
              "silent_hallucination_pct": None, "horizons": hs}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0); signal.signal(signal.SIGALRM, old)
    return ol


def run_one(spec, cfg, budget, seed, idx, timeout=6.0, memory=None,
            oracle_full_state=False, oracle_mode=None, world_factory=None):
    make_world = world_factory or Q.make_world
    eid = spec["id"]; world = make_world(eid)
    if oracle_full_state:
        # ORACLE ONLY diagnostic: expose hidden coordinates to the learner. Never used in normal benchmark.
        orig_obs = world.observe_state
        world.observe_state = lambda st: tuple(st)  # type: ignore
    cat_kind = spec["kind"]; level = spec["level"]
    hidden_scope = bool(spec["hidden_scope"]); control = bool(spec["control"]); amb = bool(spec["ambiguous"])
    t0 = time.perf_counter(); c0 = time.process_time(); timed = False; err = None
    old = signal.signal(signal.SIGALRM, _h); signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        res = construct_phase24(cfg, eid, world, budget, seed=seed + idx * 53, memory=memory)
    except Timeout:
        timed = True
        class R: pass
        res = R(); m = UnknownModel(eid, "timeout"); res.model = m
        res.gate = GatedModel(m, cfg, {}, "timeout"); res.rule_status = {}; res.rule_reasons = {}
        res.model_status = "UNKNOWN"; res.unresolved = ["timeout"]; res.counters = {"actions": 0}
        res.error = "timeout"; res.hypotheses = []; res.contradiction_trace = []
        res.metrics = {"validated_latent_discovery": False, "discovered_latent_vars": [],
                       "discovered_hypothesis": None, "failure_stage": "timeout",
                       "real_action_executions": 0, "hypothesis_attempts": 0}
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"
        class R: pass
        res = R(); m = UnknownModel(eid, err); res.model = m
        res.gate = GatedModel(m, cfg, {}, "error"); res.rule_status = {}; res.rule_reasons = {}
        res.model_status = "UNKNOWN"; res.unresolved = [str(exc)]; res.counters = {"actions": 0}
        res.error = err; res.hypotheses = []; res.contradiction_trace = []
        res.metrics = {"validated_latent_discovery": False, "discovered_latent_vars": [],
                       "discovered_hypothesis": None, "failure_stage": "error",
                       "real_action_executions": 0, "hypothesis_attempts": 0}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0); signal.signal(signal.SIGALRM, old)
    if res.error and "timeout" in str(res.error).lower(): timed = True
    # independent held-out schedules; recreate evaluation world (not the construction instance)
    eval_world = make_world(eid)
    if oracle_full_state:
        eval_world.observe_state = lambda st: tuple(st)  # type: ignore
    n_obs_eval = len(eval_world.initial()) if oracle_full_state else spec["observe_n"]
    sched_seed = 920000 + idx * 137
    primary_schedule = _make_schedule(eval_world, 1000, sched_seed)
    pe0 = time.perf_counter()
    ol = _eval_sequence(res.gate, res.model, eval_world, primary_schedule, timeout=0.8)
    primary_eval_wall = time.perf_counter() - pe0
    # multi-schedule behavioral hidden mechanism check (3 independent 250-step schedules);
    # skipped when primary rollout is already slow (counted as non-complete, never as success).
    battery_complete = bool(ol.get("horizons", {}).get("80", {}).get("complete")) and not ol.get("error")
    battery_rows = 0; battery_matched = 0
    if battery_complete and primary_eval_wall < 0.35:
        for bi in range(3):
            sch = _make_schedule(eval_world, 250, sched_seed + 7919 * (bi + 1))
            bol = _eval_sequence(res.gate, res.model, eval_world, sch, timeout=0.5)
            battery_rows += bol.get("rows", 0); battery_matched += bol.get("matched", 0)
            if bol.get("error") or not all(bol.get("horizons", {}).get(str(h), {}).get("complete") for h in (40, 80, 250)):
                battery_complete = False; break
    else:
        battery_complete = False
    m = dict(res.metrics)
    latent_vars = list(m.get("discovered_latent_vars") or [])
    latent_used = _values_used_by_latent(getattr(res.model, "to_rule_json", lambda: {})(), latent_vars)
    h80 = ol.get("horizons", {}).get("80", {}); h1000 = ol.get("horizons", {}).get("1000", {})
    complete80 = bool(h80.get("complete")); complete1000 = bool(h1000.get("complete"))
    validated = bool(m.get("validated_latent_discovery")) and bool(latent_vars) and latent_used
    genuine = bool(hidden_scope and not amb and not control and validated and complete80)
    strict1000 = bool(genuine and complete1000)
    mechanism_recovery = bool(strict1000 and battery_complete)
    construction = bool(complete80)  # ALL complete prediction trajectories (not necessarily hidden/genuine)
    false_invention = bool(control and validated)
    whole_refusal = bool(amb and ol.get("emitted", 0) == 0)
    zero_false_safe_amb = bool(amb and ol.get("false_safe_predictions", 0) == 0)
    # hypothesis attempt breakdown
    outcomes = Counter()
    fam_attempts = Counter()
    for a in (res.hypotheses or []):
        outcomes[a.get("outcome", "?")] += 1
        fam_attempts[a.get("family", "?")] += 1
    try:
        peak_mem = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except Exception:
        peak_mem = None
    return {
        "suite": "sealed24", "id": eid, "kind": cat_kind, "category": cat_kind,
        "level": level, "split": spec["split"], "config": cfg, "budget": budget,
        "seed": seed + idx * 53, "hidden_scope": hidden_scope, "control": control,
        "ambiguous": amb, "oracle_full_state": bool(oracle_full_state),
        "timed_out": timed, "error": res.error,
        "validated_latent_discovery": bool(m.get("validated_latent_discovery")),
        "latent_vars": latent_vars, "latent_used": bool(latent_used),
        "genuine_hidden_discovery": genuine, "strict1000_genuine": strict1000,
        "mechanism_recovery_multischedule": mechanism_recovery,
        "construction_success": construction,
        "false_latent_invention": false_invention,
        "correct_refusal_ambiguous": whole_refusal,
        "ambiguous_zero_false_safe": zero_false_safe_amb,
        "discovered_hypothesis": m.get("discovered_hypothesis"),
        "discovered_hypothesis_params": m.get("discovered_hypothesis_params"),
        "learned_rule_summary": getattr(res.model, "to_rule_json", lambda: {})(),
        "failures": res.unresolved, "failure_stage": m.get("failure_stage"),
        "hypothesis_attempt_count_total": int(m.get("hypothesis_attempts", 0) or 0),
        "hypothesis_attempt_outcomes": dict(outcomes), "hypothesis_family_attempts": dict(fam_attempts),
        "hypotheses_generated": m.get("phase24_hypotheses_generated"),
        "first_hypothesis_action": m.get("first_hypothesis_action"),
        "first_consistent_hypothesis_action": m.get("first_consistent_hypothesis_action"),
        "first_validated_action": m.get("first_validated_action"),
        "need_state_recognized_action": m.get("need_state_recognized_action"),
        "discovery_actions": int(m.get("real_action_executions", 0) or 0),
        "targeted_experiments": m.get("targeted_experiments", 0),
        "verification_actions": m.get("phase23_verification_actions", 0),
        "verification_cycles": m.get("phase23_verification_cycles", 0),
        "proactive_actions": m.get("phase23_proactive_actions", 0),
        "mutation_attempts": m.get("phase24_mutation_attempts", 0),
        "mutation_fits": m.get("phase24_mutation_fits", 0),
        "composed_added": m.get("phase24_composed_added", 0),
        "composed_adopted": m.get("phase24_composed_adopted", 0),
        "experiment_summary": m.get("phase24_experiment_summary"),
        "experiment_log_tail": m.get("phase24_experiment_log_tail"),
        "memory_retrievals": m.get("phase24_memory_retrievals", 0),
        "memory_challenges": m.get("phase24_memory_challenges", 0),
        "memory_applied": m.get("phase24_memory_pattern_applied", 0),
        "memory_summary": m.get("phase24_memory_summary"),
        "certificate_valid": bool(m.get("certificate_valid")),
        "uncertainty_reason": m.get("uncertainty_reason"),
        "metrics": m,
        "open_loop": ol, "open_loop_horizons": ol.get("horizons", {}),
        "battery_complete": battery_complete, "battery_rows": battery_rows,
        "battery_matched": battery_matched,
        "discovery_cpu_seconds": round(time.process_time() - c0, 5),
        "primary_eval_wall_seconds": round(primary_eval_wall, 4),
        "wall_seconds_total": round(time.perf_counter() - t0, 5),
        "peak_rss_kb": peak_mem,
    }


def _pct(k, n): return None if not n else round(100.0 * k / n, 3)


def aggregate(rs):
    n = len(rs)
    if not n: return {"n": 0}
    hid = [r for r in rs if r["hidden_scope"]]
    ctrl = [r for r in rs if r["control"]]
    amb = [r for r in rs if r["ambiguous"]]
    gen = [r for r in hid if r["genuine_hidden_discovery"]]
    strict = [r for r in hid if r["strict1000_genuine"]]
    mech = [r for r in hid if r["mechanism_recovery_multischedule"]]
    rows = sum(r["open_loop"]["rows"] for r in rs); emitted = sum(r["open_loop"]["emitted"] for r in rs)
    matched = sum(r["open_loop"]["matched"] for r in rs); wrong = sum(r["open_loop"]["wrong"] for r in rs)
    ae = sum(r["open_loop"]["accepted_emitted"] for r in rs); aw = sum(r["open_loop"]["accepted_wrong"] for r in rs)
    comp80 = sum(1 for r in rs if r["construction_success"])
    comp1000 = sum(1 for r in rs if r["open_loop_horizons"].get("1000", {}).get("complete"))
    def _agg_id(lst):
        return {k: v for k, v in Counter(r["id"] for r in lst).items()}
    return {
        "n": n, "hidden_n": len(hid), "control_n": len(ctrl), "ambiguous_n": len(amb),
        "genuine80": len(gen), "genuine1000": len(strict),
        "genuine80_pct_hidden": _pct(len(gen), len(hid)),
        "strict1000_pct_hidden": _pct(len(strict), len(hid)),
        "mechanism_recovery": len(mech), "mechanism_recovery_pct_hidden": _pct(len(mech), len(hid)),
        "construction_success": comp80, "construction_pct": _pct(comp80, n),
        "complete1000": comp1000, "complete1000_pct": _pct(comp1000, n),
        "coverage_pct": _pct(emitted, rows), "accuracy_pct": _pct(matched, rows),
        "hallucination_pct": _pct(wrong, emitted) if emitted else None,
        "false_safe": aw, "false_safe_pct_accepted": _pct(aw, ae) if ae else None,
        "latent_validated": sum(r["validated_latent_discovery"] for r in rs),
        "latent_used": sum(r["latent_used"] for r in rs),
        "false_latent_invention_controls": sum(r["false_latent_invention"] for r in ctrl),
        "ambiguous_zero_false_safe": sum(r["ambiguous_zero_false_safe"] for r in amb),
        "ambiguous_whole_model_refusal": sum(r["correct_refusal_ambiguous"] for r in amb),
        "timeouts": sum(r["timed_out"] for r in rs),
        "errors": sum(1 for r in rs if r["error"]),
        "cpu_total": round(sum(r["discovery_cpu_seconds"] for r in rs), 3),
        "wall_total": round(sum(r["wall_seconds_total"] for r in rs), 3),
        "experiment_actions_total": sum((r.get("experiment_summary") or {}).get("total_experiment_actions", 0) for r in rs),
        "verification_actions_total": sum(int(r.get("verification_actions", 0) or 0) for r in rs),
        "mutation_attempts_total": sum(int(r.get("mutation_attempts", 0) or 0) for r in rs),
        "mutation_fits_total": sum(int(r.get("mutation_fits", 0) or 0) for r in rs),
        "memory_retrievals_total": sum(int(r.get("memory_retrievals", 0) or 0) for r in rs),
        "memory_challenges_total": sum(int(r.get("memory_challenges", 0) or 0) for r in rs),
        "memory_applied_total": sum(int(r.get("memory_applied", 0) or 0) for r in rs),
        "peak_rss_kb_max": max((r.get("peak_rss_kb") or 0) for r in rs),
    }


def summarize(rs):
    out = {"overall": aggregate(rs)}
    for lv in sorted({r["level"] for r in rs}):
        rr = [r for r in rs if r["level"] == lv]
        out[f"level:{lv}"] = aggregate(rr)
    for sp in sorted({r["split"] for r in rs}):
        rr = [r for r in rs if r["split"] == sp]
        out[f"split:{sp}"] = aggregate(rr)
    for kind in sorted({r["kind"] for r in rs}):
        rr = [r for r in rs if r["kind"] == kind]
        out[f"kind:{kind}"] = aggregate(rr)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", default="A,B,C,D,E,F,G,H,I")
    ap.add_argument("--budgets", default="100,500")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--timeout", type=float, default=6.0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--splits", default="dev,holdout")
    ap.add_argument("--kinds", default="")
    ap.add_argument("--variants", default="")
    ap.add_argument("--out", default="reports/phase24-mathematical-discovery/raw/sealed24_results.json")
    ap.add_argument("--memory_path", default="")
    ap.add_argument("--run_id", default="phase24")
    ap.add_argument("--oracle_full_state", action="store_true", help="ORACLE diagnostic only, not benchmark")
    args = ap.parse_args()
    specs, _, man = suite_info()
    if args.splits:
        allowed = set(args.splits.split(",")); specs = [s for s in specs if s["split"] in allowed]
    if args.kinds:
        allowed = set(args.kinds.split(",")); specs = [s for s in specs if s["kind"] in allowed]
    if args.variants:
        vv = set(args.variants.split(","))
        specs = [s for s in specs if any(str(s["id"]).startswith("p24_") and f"_v{v}_" in s["id"] for v in vv)]
    if args.limit:
        specs = specs[:args.limit]
    budgets = [int(x) for x in args.budgets.split(",")]
    configs = [x.strip() for x in args.configs.split(",") if x.strip()]
    records = []
    t0 = time.perf_counter()
    memory = PersistentMechanismMemory(args.memory_path, run_id=args.run_id) if args.memory_path else None
    for idx, spec in enumerate(specs):
        for b in budgets:
            for cfg in configs:
                if cfg in ("H", "I"):
                    mem = memory if memory is not None else PersistentMechanismMemory(
                        f"/tmp/p24_ephemeral_{cfg}_{idx}_{b}_{args.seed}.json", run_id=args.run_id, write_through=False)
                else:
                    mem = None
                r = run_one(spec, cfg, b, args.seed, idx, timeout=args.timeout,
                            memory=mem,
                            oracle_full_state=args.oracle_full_state)
                records.append(r)
                print(f"{spec['id']} L{spec['level']} {cfg} B={b} gen={int(r['genuine_hidden_discovery'])} "
                      f"s1000={int(r['strict1000_genuine'])} mech={int(r['mechanism_recovery_multischedule'])} "
                      f"comp={int(r['construction_success'])} cov={r['open_loop']['coverage_pct']} "
                      f"acc={r['open_loop']['transition_accuracy_pct']} hall={r['open_loop']['silent_hallucination_pct']} "
                      f"act={r['discovery_actions']} hyp={r['hypotheses_generated']} "
                      f"err={r['error']} wall={r['wall_seconds_total']:.2f}", flush=True)
    payload = {"schema": "phase24_sealed_v1", "benchmark": man['benchmark'],
               "manifest": man, "elapsed_seconds": round(time.perf_counter() - t0, 2),
               "records": records, "summaries": summarize(records)}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(payload, indent=1, default=str))
    print("WROTE", args.out, len(records), "elapsed", payload["elapsed_seconds"])


if __name__ == "__main__":
    main()
