"""Phase 25 evaluation runner for historical Phase24 environments and fresh Phase25 suite."""
from __future__ import annotations
import argparse, json, random, re, signal, time, resource
from pathlib import Path
from collections import Counter
from phase21.evaluate import evaluate_strict_open_loop
from phase20.mechanisms import GatedModel
from phase17.model import UnknownModel
from phase25.engine25 import construct_phase25
from phase24.memory import PersistentMechanismMemory
from phase24 import sealed_worlds24 as Q
HORIZONS = (10, 20, 40, 80, 100, 250, 500, 1000)

class Timeout(BaseException): pass
def _h(sig, frame): raise Timeout("timeout")

def _latent_used(rule_summary, latent_vars):
    if not latent_vars: return False
    text = json.dumps(rule_summary, default=str)
    return any(re.search(r"(?<![A-Za-z0-9_])" + re.escape(str(v)) + r"(?![A-Za-z0-9_])", text) for v in latent_vars)

def _make_schedule(world, length, seed):
    rng = random.Random(seed); labels = list(world.labels())
    return [rng.choice(labels) for _ in range(length)]

def _trajectory(world, schedule):
    full = world.initial(); init = tuple(world.observe_state(full)); rows = []
    for lab in schedule:
        ns, ok = world.try_step(full, lab)
        if ok: full = tuple(ns)
        rows.append({"action": lab, "accepted": bool(ok), "state": list(world.observe_state(full)),
                     "reward": world.reward(full), "terminated": bool(world.terminated(full)),
                     "invariants": [bool(x) for x in world.invariants(full)]})
    return init, rows

def _eval_sequence(gate, model, world, schedule, timeout=0.8, oracle_full_state=False):
    init, rows = _trajectory(world, schedule)
    obs_len = len(rows[0]["state"]) if rows else len(init)
    old = signal.signal(signal.SIGALRM, _h); signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        ol = evaluate_strict_open_loop(gate, model, obs_len, init, rows, horizons=HORIZONS)
    except Timeout:
        hs = {str(h): {"rows": h, "matched": 0, "emitted": 0, "transition_accuracy_pct": 0.0,
                       "coverage_pct": 0.0, "complete": False} for h in HORIZONS if h <= len(rows)}
        ol = {"error": "evaluation_timeout", "rows": len(rows), "emitted": 0, "matched": 0, "wrong": 0,
              "accepted_emitted": 0, "accepted_wrong": 0, "false_safe_predictions": 0,
              "transition_accuracy_pct": 0.0, "coverage_pct": 0.0, "silent_hallucination_pct": None,
              "horizons": hs}
    except Exception as exc:
        hs = {str(h): {"rows": h, "matched": 0, "emitted": 0, "transition_accuracy_pct": 0.0,
                       "coverage_pct": 0.0, "complete": False} for h in HORIZONS if h <= len(rows)}
        ol = {"error": str(exc), "rows": len(rows), "emitted": 0, "matched": 0, "wrong": 0,
              "accepted_emitted": 0, "accepted_wrong": 0, "false_safe_predictions": 0,
              "transition_accuracy_pct": 0.0, "coverage_pct": 0.0, "silent_hallucination_pct": None,
              "horizons": hs}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0); signal.signal(signal.SIGALRM, old)
    return ol

def run_one(spec, cfg, budget, seed, idx, timeout=4.0, memory=None, world_factory=None,
            oracle_full_state=False):
    make_world = world_factory or Q.make_world
    eid = spec["id"]; world = make_world(eid)
    if oracle_full_state:
        world.observe_state = lambda st: tuple(st)  # type: ignore
    hidden_scope = bool(spec.get("hidden_scope", False)); control = bool(spec.get("control", False)); amb = bool(spec.get("ambiguous", False))
    level = spec.get("level", 1); kind = spec.get("kind", spec.get("category", "?"))
    t0 = time.perf_counter(); c0 = time.process_time(); timed = False; err = None
    old = signal.signal(signal.SIGALRM, _h); signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        res = construct_phase25(cfg, eid, world, budget, seed=seed + idx * 53, memory=memory)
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
    eval_world = make_world(eid)
    if oracle_full_state:
        eval_world.observe_state = lambda st: tuple(st)  # type: ignore
    sched_seed = 920000 + idx * 137
    pe0 = time.perf_counter()
    primary_schedule = _make_schedule(eval_world, 1000, sched_seed)
    ol = _eval_sequence(res.gate, res.model, eval_world, primary_schedule, timeout=0.8)
    primary_eval_wall = time.perf_counter() - pe0
    # dual-engine audit: evaluate preserved symbolic and spatial models separately if both exist
    dual_eval = None
    pm = getattr(res, "phase25_prev_model", None); sm = getattr(res, "phase25_spatial_model", None)
    if pm is not None and sm is not None:
        def _model_ol(m):
            try:
                g_at = GatedModel(m, "E", {lab: "SURVIVED" for lab in world.labels()}, None)
                o = _eval_sequence(g_at, m, eval_world, primary_schedule, timeout=0.6)
                return bool(o.get("horizons", {}).get("80", {}).get("complete")), bool(o.get("horizons", {}).get("1000", {}).get("complete")), o.get("transition_accuracy_pct"), o.get("error")
            except Exception as exc:
                return False, False, None, str(exc)
        p80, p1000, pacc, perr = _model_ol(pm)
        s80, s1000, sacc, serr = _model_ol(sm)
        dual_eval = {"prev80": p80, "prev1000": p1000, "prev_acc": pacc,
                     "spatial80": s80, "spatial1000": s1000, "spatial_acc": sacc,
                     "prev_error": perr, "spatial_error": serr}
    battery_complete = bool(ol.get("horizons", {}).get("80", {}).get("complete")) and not ol.get("error")
    battery_rows = battery_matched = 0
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
    latent_used = _latent_used(getattr(res.model, "to_rule_json", lambda: {})(), latent_vars)
    h80 = ol.get("horizons", {}).get("80", {}); h1000 = ol.get("horizons", {}).get("1000", {})
    complete80 = bool(h80.get("complete")); complete1000 = bool(h1000.get("complete"))
    validated = bool(m.get("validated_latent_discovery")) and bool(latent_vars) and latent_used
    genuine = bool(hidden_scope and not amb and not control and validated and complete80)
    strict1000 = bool(genuine and complete1000)
    mechanism_recovery = bool(strict1000 and battery_complete)
    construction = bool(complete80)
    false_invention = bool(control and validated)
    whole_refusal = bool(amb and ol.get("emitted", 0) == 0)
    zero_fs_amb = bool(amb and ol.get("false_safe_predictions", 0) == 0)
    outcomes = Counter(); fam_attempts = Counter()
    for a in (res.hypotheses or []):
        outcomes[a.get("outcome", "?")] += 1
        fam_attempts[a.get("family", "?")] += 1
    try: peak_mem = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except Exception: peak_mem = None
    return {
        "suite": spec.get("suite", "unknown"), "id": eid, "kind": kind, "category": spec.get("category", kind),
        "level": level, "split": spec.get("split", "dev"), "config": cfg, "budget": budget,
        "seed": seed + idx * 53, "hidden_scope": hidden_scope, "control": control, "ambiguous": amb,
        "timed_out": timed, "error": res.error,
        "validated_latent_discovery": bool(m.get("validated_latent_discovery")),
        "latent_vars": latent_vars, "latent_used": bool(latent_used),
        "genuine_hidden_discovery": genuine, "strict1000_genuine": strict1000,
        "mechanism_recovery_multischedule": mechanism_recovery,
        "construction_success": construction, "false_latent_invention": false_invention,
        "correct_refusal_ambiguous": whole_refusal, "ambiguous_zero_false_safe": zero_fs_amb,
        "discovered_hypothesis": m.get("discovered_hypothesis"),
        "discovered_hypothesis_params": m.get("discovered_hypothesis_params"),
        "learned_rule_summary": getattr(res.model, "to_rule_json", lambda: {})(),
        "failures": res.unresolved, "failure_stage": m.get("failure_stage"),
        "hypothesis_attempt_count_total": int(m.get("hypothesis_attempts", 0) or 0),
        "hypothesis_attempt_outcomes": dict(outcomes), "hypothesis_family_attempts": dict(fam_attempts),
        "hypotheses_generated": m.get("phase25_hypotheses_generated") or m.get("phase24_hypotheses_generated"),
        "first_hypothesis_action": m.get("first_hypothesis_action"),
        "first_consistent_hypothesis_action": m.get("first_consistent_hypothesis_action"),
        "first_validated_action": m.get("first_validated_action"),
        "need_state_recognized_action": m.get("need_state_recognized_action"),
        "discovery_actions": int(m.get("real_action_executions", 0) or 0),
        "targeted_experiments": m.get("targeted_experiments", 0),
        "verification_actions": m.get("phase23_verification_actions", 0),
        "verification_cycles": m.get("phase23_verification_cycles", 0),
        "proactive_actions": m.get("phase23_proactive_actions", 0),
        "spatial_model_used": bool(m.get("phase25_spatial_model_used")),
        "spatial_info": m.get("phase25_spatial_info"),
        "spatial_fail_reason": m.get("phase25_spatial_fail_reason"),
        "spatial_attempts": m.get("phase25_spatial_attempts", 0),
        "residual_structured": bool(m.get("phase25_residual_structured")),
        "residual_log": m.get("phase25_residual_log"),
        "dual_comparisons": m.get("phase25_dual_comparisons", 0),
        "dual_disagreements": m.get("phase25_dual_disagreements", 0),
        "dual_eval": dual_eval,
        "math_memory_retrieved": m.get("phase25_math_memory_retrieved", 0),
        "math_memory_prior_used": bool(m.get("phase25_math_memory_prior_used")),
        "math_memory_written": bool(m.get("phase25_math_memory_written")),
        "memory_summary": m.get("phase24_memory_summary") if m.get("phase24_memory_summary") else m.get("memory_summary"),
        "certificate_valid": bool(m.get("certificate_valid")),
        "uncertainty_reason": m.get("uncertainty_reason"),
        "metrics": m, "open_loop": ol, "open_loop_horizons": ol.get("horizons", {}),
        "battery_complete": battery_complete, "battery_rows": battery_rows, "battery_matched": battery_matched,
        "discovery_cpu_seconds": round(time.process_time() - c0, 5),
        "wall_seconds_total": round(time.perf_counter() - t0, 5),
        "primary_eval_wall_seconds": round(primary_eval_wall, 4),
        "peak_rss_kb": peak_mem,
    }

def _pct(k, n): return None if not n else round(100.0 * k / n, 3)
def aggregate(rs):
    n = len(rs)
    if not n: return {"n": 0}
    hid = [r for r in rs if r["hidden_scope"]]; ctrl = [r for r in rs if r["control"]]; amb = [r for r in rs if r["ambiguous"]]
    gen = [r for r in hid if r["genuine_hidden_discovery"]]; strict = [r for r in hid if r["strict1000_genuine"]]
    mech = [r for r in hid if r["mechanism_recovery_multischedule"]]
    rows = sum(r["open_loop"]["rows"] for r in rs); emitted = sum(r["open_loop"]["emitted"] for r in rs)
    matched = sum(r["open_loop"]["matched"] for r in rs); wrong = sum(r["open_loop"]["wrong"] for r in rs)
    ae = sum(r["open_loop"]["accepted_emitted"] for r in rs); aw = sum(r["open_loop"]["accepted_wrong"] for r in rs)
    comp80 = sum(1 for r in rs if r["construction_success"]); comp1000 = sum(1 for r in rs if r["open_loop_horizons"].get("1000", {}).get("complete"))
    return {"n": n, "hidden_n": len(hid), "control_n": len(ctrl), "ambiguous_n": len(amb),
            "genuine80": len(gen), "genuine1000": len(strict), "genuine80_pct_hidden": _pct(len(gen), len(hid)),
            "strict1000_pct_hidden": _pct(len(strict), len(hid)),
            "mechanism_recovery": len(mech), "mechanism_recovery_pct_hidden": _pct(len(mech), len(hid)),
            "construction_success": comp80, "construction_pct": _pct(comp80, n),
            "complete1000": comp1000, "complete1000_pct": _pct(comp1000, n),
            "coverage_pct": _pct(emitted, rows), "accuracy_pct": _pct(matched, rows),
            "hallucination_pct": _pct(wrong, emitted) if emitted else None,
            "false_safe": aw, "false_safe_pct_accepted": _pct(aw, ae) if ae else None,
            "latent_validated": sum(r["validated_latent_discovery"] for r in rs), "latent_used": sum(r["latent_used"] for r in rs),
            "spatial_model_used": sum(1 for r in rs if r.get("spatial_model_used")),
            "residual_structured": sum(1 for r in rs if r.get("residual_structured")),
            "dual_comparisons": sum(int(r.get("dual_comparisons", 0) or 0) for r in rs),
            "dual_disagreements": sum(int(r.get("dual_disagreements", 0) or 0) for r in rs),
            "dual_both_models": sum(1 for r in rs if r.get("dual_eval")),
            "dual_both_correct80": sum(1 for r in rs if (r.get("dual_eval") or {}).get("prev80") and (r.get("dual_eval") or {}).get("spatial80")),
            "dual_prev_correct80_spatial_wrong": sum(1 for r in rs if (r.get("dual_eval") or {}).get("prev80") and not (r.get("dual_eval") or {}).get("spatial80")),
            "dual_spatial_correct80_prev_wrong": sum(1 for r in rs if not (r.get("dual_eval") or {}).get("prev80") and (r.get("dual_eval") or {}).get("spatial80")),
            "dual_both_wrong80": sum(1 for r in rs if r.get("dual_eval") and not (r.get("dual_eval") or {}).get("prev80") and not (r.get("dual_eval") or {}).get("spatial80")),
            "dual_both_wrong_agreeing": sum(1 for r in rs if r.get("dual_eval") and not (r.get("dual_eval") or {}).get("prev80") and not (r.get("dual_eval") or {}).get("spatial80") and int(r.get("dual_disagreements", 0) or 0) == 0),
            "math_memory_retrieved": sum(int(r.get("math_memory_retrieved", 0) or 0) for r in rs),
            "math_memory_prior_used": sum(1 for r in rs if r.get("math_memory_prior_used")),
            "math_memory_written": sum(1 for r in rs if r.get("math_memory_written")),
            "false_latent_invention_controls": sum(r["false_latent_invention"] for r in ctrl),
            "ambiguous_zero_false_safe": sum(r["ambiguous_zero_false_safe"] for r in amb),
            "ambiguous_whole_model_refusal": sum(r["correct_refusal_ambiguous"] for r in amb),
            "timeouts": sum(r["timed_out"] for r in rs), "errors": sum(1 for r in rs if r["error"]),
            "cpu_total": round(sum(r["discovery_cpu_seconds"] for r in rs), 3),
            "wall_total": round(sum(r["wall_seconds_total"] for r in rs), 3),
            "verification_actions_total": sum(int(r.get("verification_actions", 0) or 0) for r in rs),
            "peak_rss_kb_max": max((r.get("peak_rss_kb") or 0) for r in rs)}

def summarize(rs):
    out = {"overall": aggregate(rs)}
    for lv in sorted({r["level"] for r in rs}): out[f"level:{lv}"] = aggregate([r for r in rs if r["level"] == lv])
    for sp in sorted({r["split"] for r in rs}): out[f"split:{sp}"] = aggregate([r for r in rs if r["split"] == sp])
    for kind in sorted({r["kind"] for r in rs}): out[f"kind:{kind}"] = aggregate([r for r in rs if r["kind"] == kind])
    return out
