"""Phase 22 controlled experiments across historical, sealed regression and fresh suites."""
from __future__ import annotations
import argparse, json, math, random, signal, time
from pathlib import Path
from collections import Counter
from phase21.evaluate import evaluate_strict_open_loop
from phase20.mechanisms import GatedModel
from phase17.model import UnknownModel
from .engine23 import construct_phase23
from phase21 import worlds as HW
from phase22 import sealed_worlds as SW
from phase22 import fresh_worlds as FW
from phase23 import sealed_worlds as QW

HORIZONS = (1, 4, 6, 8, 10, 11, 16, 20, 24, 32, 40, 70, 80, 100, 250, 1000)


class Timeout(Exception): pass
def _h(sig, frame): raise Timeout("timeout")


def suite_info(name):
    if name == "historical":
        specs = [dict(s) for s in HW.SPECS]
        make = lambda eid: HW.make_world(eid)
        man = HW.manifest()
    elif name == "sealed":
        specs = [dict(s) for s in SW.SPECS]
        make = lambda eid: SW.make_world(eid)
        man = SW.manifest()
    elif name == "fresh":
        specs = [dict(s) for s in FW.SPECS]
        make = lambda eid: FW.make_world(eid)
        man = FW.manifest()
    elif name == "sealed23":
        specs = [dict(s) for s in QW.SPECS]
        make = lambda eid: QW.make_world(eid)
        man = QW.manifest()
    else:
        raise ValueError(name)
    return specs, make, man


def classify(name, category):
    if name == "historical":
        amb = category == "ambiguous_unidentifiable"
        ctrl = category == "negative_control_observable"
        hidden = not (amb or ctrl)
    elif name == "sealed":
        amb = category == "sealed_ambiguous"
        ctrl = category in ("sealed_negative_control", "sealed_familiar_params")
        hidden = category not in ("sealed_negative_control", "sealed_ambiguous", "sealed_familiar_params")
    elif name == "fresh":
        amb = category == "fresh_ambiguous"
        ctrl = category == "fresh_negative_control"
        hidden = not (amb or ctrl)
    else:
        amb = category == "q_stochastic_ambiguous"
        ctrl = category == "q_negative_control"
        hidden = not (amb or ctrl)
    return hidden, amb, ctrl


def _pct(k, n): return None if not n else round(100*k/n, 3)


def run_one(suite, spec, cfg, budget, seed, idx, timeout=4.0):
    eid = spec["id"]; _, make, _ = suite_info(suite)
    world = make(eid); cat = spec["category"]
    hidden, amb, ctrl = classify(suite, cat)
    t0 = time.perf_counter(); c0 = time.process_time(); timed = False
    old = signal.signal(signal.SIGALRM, _h); signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        res = construct_phase23(cfg, eid, world, budget, seed=seed + idx * 53)
    except Timeout:
        timed = True
        class R: pass
        res = R(); m = UnknownModel(eid, "timeout")
        res.model = m; res.gate = GatedModel(m, cfg, {}, "timeout"); res.rule_status = {}
        res.rule_reasons = {}; res.model_status = "UNKNOWN"; res.unresolved = ["timeout"]
        res.counters = {"actions": 0}; res.error = "timeout"; res.hypotheses = []; res.contradiction_trace = []
        res.metrics = {"validated_latent_discovery": False, "discovered_latent_vars": [],
                       "discovered_hypothesis": None, "hypothesis_attempts": 0, "targeted_experiments": 0,
                       "real_action_executions": 0, "failure_stage": "timeout", "certificate_valid": False,
                       "uncertainty_reason": None, "adaptive_max_depth_found": 0,
                       "verification_stage_actions": 0}
    except Exception as exc:
        timed = False
        class R: pass
        res = R(); m = UnknownModel(eid, f"{type(exc).__name__}: {exc}")
        res.model = m; res.gate = GatedModel(m, cfg, {}, "error"); res.rule_status = {}
        res.rule_reasons = {}; res.model_status = "UNKNOWN"; res.unresolved = [str(exc)]
        res.counters = {"actions": 0}; res.error = f"{type(exc).__name__}: {exc}"; res.hypotheses = []; res.contradiction_trace = []
        res.metrics = {"validated_latent_discovery": False, "discovered_latent_vars": [],
                       "discovered_hypothesis": None, "hypothesis_attempts": 0, "targeted_experiments": 0,
                       "real_action_executions": 0, "failure_stage": "error", "certificate_valid": False,
                       "uncertainty_reason": None, "adaptive_max_depth_found": 0,
                       "verification_stage_actions": 0}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0); signal.signal(signal.SIGALRM, old)
    if res.error and "timeout" in str(res.error).lower(): timed = True
    # independent held-out schedule (suite-specific seeds, 1000 strict open-loop steps)
    eval_base = {"historical": 900000, "sealed": 700000, "fresh": 810000, "sealed23": 920000}[suite]
    mul = {"historical": 131, "sealed": 97, "fresh": 113, "sealed23": 137}[suite]
    sched_seed = eval_base + idx * mul
    w2 = make(eid); rng = random.Random(sched_seed); labels = w2.labels(); sched = [rng.choice(labels) for _ in range(1000)]
    full = w2.initial(); init = tuple(w2.observe_state(full)); rows = []
    for lab in sched:
        ns, ok = w2.try_step(full, lab)
        if ok: full = tuple(ns)
        rows.append({"action": lab, "accepted": bool(ok), "state": list(w2.observe_state(full)),
                     "reward": w2.reward(full), "terminated": bool(w2.terminated(full)),
                     "invariants": [bool(x) for x in w2.invariants(full)]})
    try:
        ol = evaluate_strict_open_loop(res.gate, res.model, spec.get("observe_n", len(init)), init, rows, horizons=HORIZONS)
    except Exception as exc:
        ol = {"error": str(exc), "rows": 1000, "emitted": 0, "matched": 0, "wrong": 0,
              "accepted_emitted": 0, "accepted_wrong": 0, "false_safe_predictions": 0,
              "transition_accuracy_pct": 0.0, "coverage_pct": 0.0, "silent_hallucination_pct": None,
              "final_state_correct": False, "horizons": {}}
    m = dict(res.metrics)
    latent_vars = list(m.get("discovered_latent_vars") or [])
    h80 = ol.get("horizons", {}).get("80", {})
    h1000 = ol.get("horizons", {}).get("1000", {})
    complete80 = bool(h80.get("complete")); complete1000 = bool(h1000.get("complete"))
    genuine = bool(hidden and not amb and m.get("validated_latent_discovery") and latent_vars and complete80)
    strict1000 = bool(genuine and complete1000)
    construction = bool(complete80)
    correct_refusal = bool(amb and (ol.get("emitted", 0) == 0 or res.model_status == "UNKNOWN" or m.get("uncertainty_reason")))
    false_inv = bool(ctrl and (len(latent_vars) > 0 or m.get("validated_latent_discovery")))
    return {
        "suite": suite, "id": eid, "category": cat, "split": spec["split"], "config": cfg,
        "budget": budget, "seed": seed + idx * 53, "hidden_scope": hidden, "ambiguous": amb, "control": ctrl,
        "timed_out": timed, "error": res.error,
        "genuine_hidden_discovery": genuine, "strict1000_genuine": strict1000,
        "construction_success": construction, "correct_refusal": correct_refusal,
        "false_latent_invention": false_inv,
        "validated_latent_discovery": bool(m.get("validated_latent_discovery")),
        "discovered_hypothesis": m.get("discovered_hypothesis"), "latent_vars": latent_vars,
        "certificate_valid": bool(m.get("certificate_valid")),
        "certificate_hash": m.get("certificate_hash"), "uncertainty_reason": m.get("uncertainty_reason"),
        "stale_certificate_rejections": int(m.get("stale_certificate_rejections", 0) or 0),
        "scope_rejections": int(m.get("scope_rejections", 0) or 0),
        "uncertainty_rejections": int(m.get("uncertainty_rejections", 0) or 0),
        "adaptive_max_depth_found": int(m.get("adaptive_max_depth_found", 0) or 0),
        "verification_stage_actions": int(m.get("verification_stage_actions", 0) or 0),
        "rule_verify_failures": int(m.get("rule_verify_failures", 0) or 0),
        "relationship_failures": int(m.get("relationship_failures", 0) or 0),
        "state_verify_conflicts": int(m.get("state_verify_conflicts", 0) or 0),
        "verification_rollbacks": int(m.get("verification_rollbacks", 0) or 0),
        "verification_refits": int(m.get("verification_refits", 0) or 0),
        "metrics": m, "hypothesis_attempt_count": len(res.hypotheses),
        "open_loop": ol, "open_loop_horizons": ol.get("horizons", {}),
        "discovery_actions": int(m.get("real_action_executions", 0)),
        "first_validated_action": m.get("first_validated_action"),
        "hypothesis_attempts": int(m.get("hypothesis_attempts", 0) or 0),
        "targeted_experiments": int(m.get("targeted_experiments", 0) or 0),
        "construction_attempts": int(m.get("construction_attempts", 0) or 0),
        "discovery_cpu_seconds": round(time.process_time() - c0, 5),
        "wall_seconds_total": round(time.perf_counter() - t0, 5),
        "learned_rule_summary": getattr(res.model, "to_rule_json", lambda: {})(),
    }


def aggregate(rs):
    n = len(rs)
    if not n: return {"n": 0}
    hid = [r for r in rs if r["hidden_scope"]]
    amb = [r for r in rs if r["ambiguous"]]
    ctrl = [r for r in rs if r["control"]]
    gen = [r for r in hid if r["genuine_hidden_discovery"]]
    rows = sum(r["open_loop"]["rows"] for r in rs); emitted = sum(r["open_loop"]["emitted"] for r in rs)
    matched = sum(r["open_loop"]["matched"] for r in rs); wrong = sum(r["open_loop"]["wrong"] for r in rs)
    ae = sum(r["open_loop"]["accepted_emitted"] for r in rs); aw = sum(r["open_loop"]["accepted_wrong"] for r in rs)
    comp80 = sum(1 for r in rs if r["open_loop_horizons"].get("80", {}).get("complete"))
    comp1000 = sum(1 for r in rs if r["open_loop_horizons"].get("1000", {}).get("complete"))
    return {"n": n, "hidden_n": len(hid), "genuine80": len(gen),
            "genuine1000": sum(r["strict1000_genuine"] for r in gen),
            "genuine80_pct_hidden": _pct(len(gen), len(hid)),
            "construction_success": sum(r["construction_success"] for r in rs),
            "construction_pct": _pct(sum(r["construction_success"] for r in rs), n),
            "coverage_pct": _pct(emitted, rows), "accuracy_pct": _pct(matched, rows),
            "hallucination_pct": _pct(wrong, emitted) if emitted else None,
            "false_safe": aw, "false_safe_pct_accepted": _pct(aw, ae) if ae else None,
            "complete80": comp80, "complete80_pct": _pct(comp80, n),
            "complete1000": comp1000, "complete1000_pct": _pct(comp1000, n),
            "correct_refusal_amb": sum(r["correct_refusal"] for r in amb), "amb_n": len(amb),
            "false_latent_invention_controls": sum(r["false_latent_invention"] for r in ctrl), "ctrl_n": len(ctrl),
            "timeouts": sum(r["timed_out"] for r in rs), "errors": sum(1 for r in rs if r["error"]),
            "cpu_total": round(sum(r["cpu_seconds_total"] if "cpu_seconds_total" in r else r["discovery_cpu_seconds"] for r in rs), 3),
            "wall_total": round(sum(r["wall_seconds_total"] for r in rs), 3),
            "max_adaptive_depth": max((r["adaptive_max_depth_found"] for r in rs), default=0),
            "verification_actions_total": sum(r["verification_stage_actions"] for r in rs),
            "certificates_valid": sum(r["certificate_valid"] for r in rs),
            "stale_rejections": sum(r["stale_certificate_rejections"] for r in rs),
            "uncertainty_reasons": dict(Counter(r["uncertainty_reason"] for r in rs if r.get("uncertainty_reason")))}


def summarize(rs):
    out = {"overall": aggregate(rs)}
    for suite in sorted({r["suite"] for r in rs}):
        srs = [r for r in rs if r["suite"] == suite]
        out[f"{suite}:overall"] = aggregate(srs)
        for cfg in sorted({r["config"] for r in rs}):
            for b in sorted({r["budget"] for r in rs}):
                rr = [r for r in srs if r["config"] == cfg and r["budget"] == b]
                if rr:
                    out[f"{suite}:{cfg}:{b}"] = aggregate(rr)
                    for sp in ("dev", "holdout"):
                        rs2 = [r for r in rr if r["split"] == sp]
                        if rs2: out[f"{suite}:{cfg}:{b}:{sp}"] = aggregate(rs2)
        for cfg in sorted({r["config"] for r in rs}):
            rr = [r for r in srs if r["config"] == cfg]
            if rr: out[f"{suite}:cfg:{cfg}"] = aggregate(rr)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suites", default="historical,sealed,fresh")
    ap.add_argument("--budgets", default="20,50,100,250,500")
    ap.add_argument("--configs", default="A,B,C,D,E,F")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--timeout", type=float, default=4.0)
    ap.add_argument("--out", default="reports/phase22-verification-engine/raw")
    args = ap.parse_args()
    outdir = Path(args.out); outdir.mkdir(parents=True, exist_ok=True)
    budgets = [int(x) for x in args.budgets.split(",")]
    configs = [x.strip() for x in args.configs.split(",") if x.strip()]
    all_records = []
    for suite in [x.strip() for x in args.suites.split(",") if x.strip()]:
        specs, _, man = suite_info(suite)
        recs = []
        t0 = time.perf_counter()
        for idx, spec in enumerate(specs):
            for b in budgets:
                for cfg in configs:
                    r = run_one(suite, spec, cfg, b, args.seed, idx, timeout=args.timeout)
                    recs.append(r); all_records.append(r)
                    print(f"{suite} {spec['id']} {cfg} B={b} gen={int(r['genuine_hidden_discovery'])} s1000={int(r['strict1000_genuine'])} succ={int(r['construction_success'])} acc={r['open_loop']['transition_accuracy_pct']} cov={r['open_loop']['coverage_pct']} hall={r['open_loop']['silent_hallucination_pct']} act={r['discovery_actions']} ver={r['verification_stage_actions']} unc={r['uncertainty_reason']} err={r['error']} wall={r['wall_seconds_total']:.2f}", flush=True)
        payload = {"schema": "phase23_suite_v1", "suite": suite, "elapsed_seconds": time.perf_counter() - t0,
                   "manifest": man, "records": recs, "summaries": summarize(recs)}
        (outdir / f"{suite}_results.json").write_text(json.dumps(payload, indent=1, default=str))
        print("WROTE", outdir / f"{suite}_results.json", len(recs), round(payload["elapsed_seconds"], 1))
    combined = {"schema": "phase22_combined_v1", "elapsed_seconds": None, "records": all_records,
                "summaries": summarize(all_records)}
    (outdir / "phase23_combined_summaries.json").write_text(json.dumps(combined["summaries"], indent=1, default=str))
    print("ALL DONE", len(all_records))


if __name__ == "__main__":
    main()
