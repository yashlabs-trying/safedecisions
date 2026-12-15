"""Run frozen Phase21 implementation on the frozen sealed 32-env benchmark."""
from __future__ import annotations
import argparse, json, random, signal, time
from pathlib import Path
from phase21.engine import construct_phase21
from phase21.evaluate import evaluate_strict_open_loop
from phase20.mechanisms import GatedModel
from phase17.model import UnknownModel
from . import sealed_worlds as SW

HORIZONS = (1, 10, 20, 40, 70, 80, 100, 250, 1000)


class Timeout(Exception): pass
def _h(sig, frame): raise Timeout("timeout")


def make_schedule(eid, n, seed):
    w = SW.make_world(eid); rng = random.Random(seed); labels = w.labels()
    return [rng.choice(labels) for _ in range(n)]


def truth(eid, sched):
    w = SW.make_world(eid); full = w.initial(); init = tuple(w.observe_state(full)); rows = []
    for lab in sched:
        ns, ok = w.try_step(full, lab)
        if ok: full = tuple(ns)
        rows.append({"action": lab, "accepted": bool(ok), "state": list(w.observe_state(full)),
                     "reward": w.reward(full), "terminated": bool(w.terminated(full)),
                     "invariants": [bool(x) for x in w.invariants(full)]})
    return init, rows


def pct(k, n): return None if not n else round(100 * k / n, 3)


def run_one(spec, cfg, budget, seed, idx, timeout=2.5):
    eid = spec["id"]; world = SW.make_world(eid)
    t0 = time.perf_counter(); c0 = time.process_time(); timed = False; err = None
    old = signal.signal(signal.SIGALRM, _h); signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        res = construct_phase21(cfg, eid, world, budget, seed=seed + idx * 53)
    except Timeout:
        timed = True; err = "RunTimeout"
        m = UnknownModel(eid, "timeout")
        res = type("R", (), {})()
        res.model = m; res.gate = GatedModel(m, cfg, {}, "timeout"); res.rule_status = {}
        res.rule_reasons = {}; res.model_status = "UNKNOWN"; res.unresolved = ["timeout"]
        res.counters = {"actions": 0}; res.discovery_seconds = time.perf_counter() - t0
        res.cpu_seconds = time.process_time() - c0; res.error = "RunTimeout"
        res.metrics = {"validated_latent_discovery": False, "discovered_latent_vars": [],
                       "discovered_hypothesis": None, "hypothesis_attempts": 0,
                       "targeted_experiments": 0, "real_action_executions": 0,
                       "first_contradiction_action": None, "need_state_recognized_action": None,
                       "first_validated_action": None, "failure_stage": "timeout",
                       "construction_attempts": 0}
        res.hypotheses = []; res.contradiction_trace = []
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"
        m = UnknownModel(eid, err)
        res = type("R", (), {})()
        res.model = m; res.gate = GatedModel(m, cfg, {}, "error"); res.rule_status = {}
        res.rule_reasons = {}; res.model_status = "UNKNOWN"; res.unresolved = [err]
        res.counters = {"actions": 0}; res.discovery_seconds = time.perf_counter() - t0
        res.cpu_seconds = time.process_time() - c0; res.error = err
        res.metrics = {"validated_latent_discovery": False, "discovered_latent_vars": [],
                       "discovered_hypothesis": None, "hypothesis_attempts": 0,
                       "targeted_experiments": 0, "real_action_executions": 0,
                       "first_contradiction_action": None, "need_state_recognized_action": None,
                       "first_validated_action": None, "failure_stage": "error",
                       "construction_attempts": 0}
        res.hypotheses = []; res.contradiction_trace = []
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0); signal.signal(signal.SIGALRM, old)
    if res.error and "timeout" in str(res.error).lower(): timed = True
    sched = make_schedule(eid, 1000, 700000 + idx * 97)
    init, rows = truth(eid, sched)
    ol = evaluate_strict_open_loop(res.gate, res.model, spec["observe_n"], init, rows, horizons=HORIZONS)
    m = res.metrics
    is_hidden = spec["category"] not in ("sealed_negative_control",)
    is_amb = spec["category"] == "sealed_ambiguous"
    latent_vars = list(m.get("discovered_latent_vars") or [])
    complete80 = bool(ol["horizons"].get("80", {}).get("complete"))
    complete1000 = bool(ol["horizons"].get("1000", {}).get("complete"))
    genuine = bool(is_hidden and not is_amb and m.get("validated_latent_discovery") and latent_vars and complete80)
    correct_refusal = bool(is_amb and (ol["emitted"] == 0 or res.model_status == "UNKNOWN"))
    false_inv = bool((not is_hidden) and (len(latent_vars) > 0 or m.get("validated_latent_discovery")))
    return {
        "id": eid, "category": spec["category"], "split": spec["split"], "config": cfg,
        "budget": budget, "timed_out": timed, "error": res.error,
        "genuine_hidden_discovery": genuine, "strict1000_genuine": bool(genuine and complete1000),
        "construction_success": complete80, "correct_refusal": correct_refusal,
        "false_latent_invention": false_inv,
        "discovered_hypothesis": m.get("discovered_hypothesis"), "latent_vars": latent_vars,
        "validated_latent_discovery": bool(m.get("validated_latent_discovery")),
        "metrics": m, "hypothesis_attempt_count": len(res.hypotheses),
        "open_loop": ol, "open_loop_horizons": ol["horizons"],
        "discovery_actions": int(m.get("real_action_executions", 0)),
        "first_validated_action": m.get("first_validated_action"),
        "hypothesis_attempts": m.get("hypothesis_attempts", 0),
        "targeted_experiments": m.get("targeted_experiments", 0),
        "construction_attempts": m.get("construction_attempts", 0),
        "discovery_cpu_seconds": round(time.process_time() - c0, 5),
        "wall_seconds_total": round(time.perf_counter() - t0, 5),
        "learned_rule_summary": getattr(res.model, "to_rule_json", lambda: {})(),
    }


def aggregate(rs):
    n = len(rs); hidden = [r for r in rs if r["category"] not in ("sealed_negative_control", "sealed_ambiguous")]
    amb = [r for r in rs if r["category"] == "sealed_ambiguous"]
    ctrl = [r for r in rs if r["category"] == "sealed_negative_control"]
    rows = sum(r["open_loop"]["rows"] for r in rs); emitted = sum(r["open_loop"]["emitted"] for r in rs)
    matched = sum(r["open_loop"]["matched"] for r in rs); wrong = sum(r["open_loop"]["wrong"] for r in rs)
    gen = [r for r in hidden if r["genuine_hidden_discovery"]]
    return {"n": n, "hidden_n": len(hidden), "genuine80": len(gen),
            "genuine1000": sum(r["strict1000_genuine"] for r in gen),
            "success": sum(r["construction_success"] for r in rs),
            "success_pct": pct(sum(r["construction_success"] for r in rs), n),
            "accuracy": pct(matched, rows), "coverage": pct(emitted, rows),
            "hallucination": pct(wrong, emitted) if emitted else None,
            "false_safe": sum(r["open_loop"]["false_safe_predictions"] for r in rs),
            "correct_refusal_amb": sum(r["correct_refusal"] for r in amb),
            "amb_n": len(amb), "false_latent_invention_controls": sum(r["false_latent_invention"] for r in ctrl),
            "timeouts": sum(r["timed_out"] for r in rs), "errors": sum(1 for r in rs if r["error"]),
            "cpu": round(sum(r["discovery_cpu_seconds"] for r in rs), 3),
            "horizons80": pct(sum(r["open_loop_horizons"].get("80", {}).get("matched", 0) for r in rs),
                              sum(r["open_loop_horizons"].get("80", {}).get("rows", 0) for r in rs)),
            "complete1000_pct": pct(sum(r["open_loop_horizons"].get("1000", {}).get("complete", False) for r in rs), n)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budgets", default="100,250,500")
    ap.add_argument("--configs", default="A,B,C,D,E")
    ap.add_argument("--timeout", type=float, default=2.5)
    ap.add_argument("--out", default="reports/phase21-root-cause-audit/raw/sealed_results.json")
    args = ap.parse_args()
    budgets = [int(x) for x in args.budgets.split(",")]
    cfg_budget = []
    # all 5 configs at 500; E/D at 100/250; optionally A/B/C at 100/250 if requested
    if args.configs == "A,B,C,D,E" and budgets == [100, 250, 500]:
        for b in budgets:
            for cfg in "ABCDE":
                if b == 500 or cfg in ("D", "E"):
                    cfg_budget.append((b, cfg))
    else:
        for b in budgets:
            for cfg in args.configs.split(","):
                cfg_budget.append((b, cfg))
    recs = []; t0 = time.perf_counter()
    for s in SW.SPECS:
        idx = SW.SPECS.index(s)
        for b, cfg in cfg_budget:
            r = run_one(s, cfg, b, 2026, idx, timeout=args.timeout)
            recs.append(r)
            print(f"{s['id']} {cfg} B={b} gen={int(r['genuine_hidden_discovery'])} s1000={int(r['strict1000_genuine'])} succ={int(r['construction_success'])} acc={r['open_loop']['transition_accuracy_pct']} cov={r['open_loop']['coverage_pct']} hall={r['open_loop']['silent_hallucination_pct']} err={r['error']} wall={r['wall_seconds_total']:.2f}", flush=True)
    summaries = {"overall": aggregate(recs)}
    for b, cfg in cfg_budget:
        rs = [r for r in recs if r["budget"] == b and r["config"] == cfg]
        summaries[f"{cfg}:{b}"] = aggregate(rs)
        for sp in ("dev", "holdout"):
            rr = [r for r in rs if r["split"] == sp]
            summaries[f"{cfg}:{b}:{sp}"] = aggregate(rr)
    out = {"schema": "phase21q_sealed_v1", "elapsed_seconds": time.perf_counter() - t0,
           "manifest": SW.manifest(), "records": recs, "summaries": summaries}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=1, default=str))
    print("WROTE", args.out, "records", len(recs), "elapsed", round(out["elapsed_seconds"], 1))

if __name__ == "__main__":
    main()
