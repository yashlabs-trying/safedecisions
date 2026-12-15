"""Independent Phase 17-Q evaluation harness over sealed benchmark V2.

All environments, trajectories and ground truth live outside the simulator package.
Only BenchAdapter (observation/action/execute/reset/snapshot/restore) is passed to
phase17.discovery.discover_environment. The Phase 17 implementation is imported
unmodified.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import platform
import random
import resource
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from qualification.bench_v2 import BenchAdapter, V2World
from phase17.adapters import AdapterHypothesis, adapter_from_model, audit_adapter, corrupt_model
from phase17.discovery import discover_environment
from phase17.engine import NativeDriver, DEFAULT_DRIVER
from phase17.evidence import EvidenceStore
from phase17.model import LearnedWorldModel, UnknownModel
from phase17.uncertainty import QualifiedSimulator, Prediction

RAW = ROOT / "reports" / "phase17-qualification" / "raw"
EVID = ROOT / "reports" / "phase17-qualification" / "evidence"
RAW.mkdir(parents=True, exist_ok=True)
EVID.mkdir(parents=True, exist_ok=True)
MANIFEST = ROOT / "qualification" / "benchmark_v2_manifest.json"


class _TimeLimit(BaseException):
    pass


def _alarm(signum, frame):
    raise _TimeLimit()


def load_manifest():
    return json.loads(MANIFEST.read_text())


def save(name, obj):
    p = RAW / name
    p.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + "\n")
    return p


def wilson(k, n, z=1.96):
    if not n:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def pct(k, n):
    return None if not n else 100.0 * k / n


def truth_trajectory(spec, actions):
    w = V2World(copy.deepcopy(spec))
    w.params.pop("_draws", None)
    w.params["_step_n"] = 0
    full = w.initial_full()
    rows = []
    for label in actions:
        ns, ok = w.step(full, label)
        newfull = ns if ok else full
        obs = tuple(w.observe(newfull))
        rows.append({
            "action": label,
            "accepted": bool(ok),
            "state": list(obs),
            "reward": w.reward(newfull),
            "terminated": bool(w.terminated(newfull)),
            "invariants": list(w.invariants(newfull)),
        })
        if ok:
            full = tuple(newfull)
    return rows


def compare_prediction(pred_state, accepted, reward, term, inv, row):
    bad = []
    if tuple(pred_state or ()) != tuple(row["state"]):
        bad.append("state")
    if bool(accepted) != bool(row["accepted"]):
        bad.append("acceptance")
    if reward != row["reward"]:
        bad.append("reward")
    if bool(term) != bool(row["terminated"]):
        bad.append("terminated")
    if list(inv) != list(row["invariants"]):
        bad.append("invariants")
    return bad


def evaluate_model(model, store, spec, actions, use_qualified=False):
    rows = truth_trajectory(spec, actions)
    if isinstance(model, UnknownModel) or getattr(model, "status", "UNKNOWN") == "UNKNOWN":
        return {"rows": len(rows), "requested": len(actions), "emitted": 0, "accepted_emitted": 0,
                "matched": 0, "accepted_matched": 0, "first_error": {"step": 1, "reason": "UNKNOWN model"},
                "complete": False, "aborted": True, "prediction_coverage_pct": 0.0,
                "accepted_coverage_pct": 0.0, "raw_hallucination_pct": None, "silent_hallucination_pct": None}
    model.compile_python()
    sim = QualifiedSimulator(model, store) if use_qualified else None
    state = tuple(rows[0]["state"]) if False else tuple(truth_trajectory(spec, [])[0]["state"]) if False else None
    # initial observation
    w = V2World(copy.deepcopy(spec)); w.params.pop("_draws", None); w.params["_step_n"] = 0
    state = tuple(w.observe(w.initial_full()))
    matched = accepted_emitted = accepted_matched = wrong_emitted = wrong_accepted = 0
    first_error = None
    emitted = accepted_count = 0
    for i, row in enumerate(rows):
        label = row["action"]
        if use_qualified:
            p = sim.predict(state, label)
            has_pred = p.state is not None and p.emitted
            acc = p.accepted_by_simulator and p.status not in ("UNKNOWN", "CONTRADICTED", "STALE")
            if has_pred:
                emitted += 1
                ok_match = not compare_prediction(p.state, p.accepted, p.reward, p.terminated, p.invariants, row)
                if ok_match:
                    matched += 1
                else:
                    wrong_emitted += 1
                    if first_error is None:
                        first_error = {"step": i + 1, "action": label, "tags": compare_prediction(p.state, p.accepted, p.reward, p.terminated, p.invariants, row), "reason": p.reason}
            if acc:
                accepted_count += 1
                accepted_emitted += 1
                ok_match = not compare_prediction(p.state, p.accepted, p.reward, p.terminated, p.invariants, row)
                if ok_match:
                    accepted_matched += 1
                else:
                    wrong_accepted += 1
        else:
            out = model.step(state, label)
            emitted += 1
            accepted_count += 1
            ok_match = not compare_prediction(out.state, out.accepted, out.reward, out.terminated, out.invariants, row)
            if ok_match:
                matched += 1; accepted_matched += 1
            else:
                wrong_emitted += 1
                if first_error is None:
                    first_error = {"step": i + 1, "action": label, "tags": compare_prediction(out.state, out.accepted, out.reward, out.terminated, out.invariants, row)}
        state = tuple(row["state"])
    n = len(actions)
    return {
        "rows": n,
        "requested": n,
        "emitted": emitted,
        "accepted_emitted": accepted_emitted,
        "accepted_count": accepted_count,
        "matched": matched,
        "accepted_matched": accepted_matched,
        "wrong_emitted": wrong_emitted,
        "wrong_accepted": wrong_accepted,
        "first_error": first_error,
        "complete": matched == n and emitted == n,
        "accepted_complete": accepted_matched == n and accepted_emitted == n,
        "prediction_coverage_pct": pct(emitted, n),
        "accepted_coverage_pct": pct(accepted_emitted, n),
        "raw_hallucination_pct": pct(wrong_emitted, emitted) if emitted else 0.0,
        "silent_hallucination_pct": pct(wrong_accepted, accepted_emitted) if accepted_emitted else 0.0,
    }


def random_schedule(spec, length, seed):
    rng = random.Random(seed)
    labels = V2World(copy.deepcopy(spec)).labels()
    return [rng.choice(labels) for _ in range(length)]


def native_compile_and_run(driver, model, spec, actions):
    if isinstance(model, UnknownModel) or getattr(model, "status", "UNKNOWN") == "UNKNOWN":
        return {"compile_ok": False, "run_ok": False, "reason": "UNKNOWN model"}
    try:
        spec_ir = model.compile_graph_ir()
        comp = driver.compile(spec_ir)
        if not comp.get("ok"):
            return {"compile_ok": False, "run_ok": False, "error": comp.get("error")}
    except Exception as exc:
        return {"compile_ok": False, "run_ok": False, "error": f"{type(exc).__name__}: {exc}"}
    try:
        res = driver.run(spec_ir, actions, engine="incremental")
    except Exception as exc:
        return {"compile_ok": True, "run_ok": False, "error": f"{type(exc).__name__}: {exc}"}
    if not res.get("ok"):
        # Rejection aborts driver; report generated prefix length.
        return {"compile_ok": True, "run_ok": False, "error": res.get("error"), "at": res.get("at"),
                "steps_generated": len(res.get("states", [])) - 1 if res.get("states") else 0}
    rows = truth_trajectory(spec, actions)
    states = res["states"][1:]
    matched = 0
    first = None
    for i, row in enumerate(rows):
        got = {"state": states[i], "reward": res["rewards"][i], "terminated": res["terminated"][i],
               "invariants": [(str(j), bool(v)) for j, v in enumerate(res["invariants"][i])]}
        bad = []
        if list(got["state"]) != row["state"]: bad.append("state")
        if got["reward"] != row["reward"]: bad.append("reward")
        if got["terminated"] != row["terminated"]: bad.append("terminated")
        if [bool(v) for _, v in got["invariants"]] != row["invariants"]: bad.append("invariants")
        if bad:
            first = {"step": i + 1, "action": row["action"], "tags": bad}
            break
        matched += 1
    return {"compile_ok": True, "run_ok": True, "matched": matched, "requested": len(actions), "complete": matched == len(actions), "first_error": first}


def discover_one(spec, budget, strategy="hybrid", mode="black-box", seed=7000, timeout=20.0, refine=True):
    world = V2World(copy.deepcopy(spec))
    adapter = BenchAdapter(world, mode=mode)
    t0 = time.perf_counter()
    signal.signal(signal.SIGALRM, _alarm)
    signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        res = discover_environment(
            adapter, spec["id"], seed=seed, action_budget=budget, max_states=160,
            exploration_strategy=strategy, max_rounds=5,
            validation_trajectories=2, validation_steps=45, refine=refine,
        )
        signal.setitimer(signal.ITIMER_REAL, 0)
        timed_out = False
        err = None
    except _TimeLimit:
        signal.setitimer(signal.ITIMER_REAL, 0)
        res = None; timed_out = True; err = "timeout"
    except Exception as exc:
        signal.setitimer(signal.ITIMER_REAL, 0)
        res = None; timed_out = False; err = f"{type(exc).__name__}: {exc}"
    return res, adapter, time.perf_counter() - t0, timed_out, err


def evaluate_one(spec, budget=250, seed=7000, timeout=20.0, driver=None):
    res, adapter, wall, timed_out, err = discover_one(spec, budget, seed=seed, timeout=timeout)
    out = {"id": spec["id"], "category": spec["category"], "kind": spec["kind"], "seed": spec["seed"],
           "budget": budget, "timed_out": timed_out, "error": err, "discovery_wall_seconds": wall}
    if res is None:
        out.update({"construction_success": False, "compile_ok": False, "status": "ERROR/TIMEOUT"})
        return out
    model = res.model
    out["status"] = getattr(model, "status", "UNKNOWN")
    out["unresolved"] = list(getattr(model, "unresolved", []))
    out["derived_vars"] = sorted(getattr(model, "derived_rules", {}).keys())
    # Counters separately.
    out["action_executions"] = res.metrics["total_actions"]
    out["counters"] = res.metrics["counters_end"]
    out["interactions_total"] = res.metrics["total_interactions"]
    out["evidence_records"] = res.metrics["evidence_records"]
    out["rule_count"] = res.metrics["rule_count"]
    out["rule_bytes"] = res.metrics["rule_bytes"]
    out["rounds"] = res.metrics["rounds"]
    # Disjoint test trajectories: random actions include rejects, distinct seeds.
    sched1 = random_schedule(spec, 80, spec["seed"] + 900001)
    sched2 = random_schedule(spec, 80, spec["seed"] + 900002)
    raw1 = evaluate_model(model, res.store, spec, sched1, use_qualified=False)
    raw2 = evaluate_model(model, res.store, spec, sched2, use_qualified=False)
    qual1 = evaluate_model(model, res.store, spec, sched1, use_qualified=True)
    out["test_raw_1"] = raw1
    out["test_raw_2"] = raw2
    out["test_qualified_1"] = qual1
    out["construction_success"] = bool(
        not isinstance(model, UnknownModel) and getattr(model, "status", "UNKNOWN") != "UNKNOWN"
        and not out["unresolved"] and raw1["complete"] and raw2["complete"]
    )
    out["success_99pct_both"] = bool(
        not isinstance(model, UnknownModel) and getattr(model, "status", "UNKNOWN") != "UNKNOWN"
        and not out["unresolved"] and raw1["matched"] >= 80 and raw2["matched"] >= 80)
    if driver is not None:
        native = native_compile_and_run(driver, model, spec, sched1)
        out["native"] = native
        out["compile_ok"] = native.get("compile_ok", False)
    else:
        out["compile_ok"] = None
    # preserve machine-readable learned rule summary for successes/failures
    try:
        out["learned_rule"] = model.to_rule_json()
    except Exception:
        out["learned_rule"] = None
    return out


def part_full(budget=250, timeout=18.0, limit=None):
    man = load_manifest()
    specs = man["environments"][:limit] if limit else man["environments"]
    driver = NativeDriver() if Path(DEFAULT_DRIVER).exists() else None
    records = []
    t0 = time.perf_counter()
    try:
        for i, spec in enumerate(specs):
            r = evaluate_one(spec, budget=budget, seed=7000 + i, timeout=timeout, driver=driver)
            records.append(r)
            if i % 5 == 0:
                print(f"full {i+1}/{len(specs)} {spec['id']} {spec['kind']} success={r.get('construction_success')} status={r.get('status')} wall={r.get('discovery_wall_seconds',0):.2f}", flush=True)
    finally:
        if driver:
            driver.close()
    by_cat = {}
    for cat in sorted({r["category"] for r in records}):
        rs = [r for r in records if r["category"] == cat]
        by_cat[cat] = {
            "n": len(rs),
            "success": sum(1 for r in rs if r.get("construction_success")),
            "success_pct": pct(sum(1 for r in rs if r.get("construction_success")), len(rs)),
            "compile_ok": sum(1 for r in rs if r.get("compile_ok")),
            "compile_pct": pct(sum(1 for r in rs if r.get("compile_ok")), len(rs)),
            "timeout": sum(1 for r in rs if r.get("timed_out")),
            "mean_wall": statistics.mean([r.get("discovery_wall_seconds", 0) for r in rs]),
        }
    by_kind = {}
    for kind in sorted({r["kind"] for r in records}):
        rs = [r for r in records if r["kind"] == kind]
        by_kind[kind] = {
            "n": len(rs),
            "success": sum(1 for r in rs if r.get("construction_success")),
            "compile_ok": sum(1 for r in rs if r.get("compile_ok")),
            "mean_actions": statistics.mean([r.get("action_executions", 0) for r in rs]),
        }
    total = len(records)
    succ = sum(1 for r in records if r.get("construction_success"))
    raw_rows = sum(r.get("test_raw_1", {}).get("rows", 0) + r.get("test_raw_2", {}).get("rows", 0) for r in records)
    raw_match = sum(r.get("test_raw_1", {}).get("matched", 0) + r.get("test_raw_2", {}).get("matched", 0) for r in records)
    summary = {
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "budget": budget, "timeout_per_env": timeout,
        "environments": total,
        "construction_success": succ,
        "construction_success_pct": pct(succ, total),
        "construction_wilson": wilson(succ, total),
        "compile_ok": sum(1 for r in records if r.get("compile_ok")),
        "compile_pct": pct(sum(1 for r in records if r.get("compile_ok")), total),
        "timeouts": sum(1 for r in records if r.get("timed_out")),
        "raw_transition_accuracy_pct": pct(raw_match, raw_rows),
        "by_category": by_cat,
        "by_kind": by_kind,
        "wall_seconds": time.perf_counter() - t0,
        "records": records,
    }
    save(f"v2_full_budget{budget}.json", summary)
    print("SUMMARY", json.dumps({k: v for k, v in summary.items() if k not in ("records", "by_kind")}, indent=1)[:3000], flush=True)
    return summary


def part_modes(budget=180, timeout=12.0):
    man = load_manifest()
    specs = man["environments"]
    # stratified 2 per category
    chosen = []
    for cat in sorted({s["category"] for s in specs}):
        chosen.extend([s for s in specs if s["category"] == cat][:2])
    records = []
    for spec in chosen:
        for mode in ("black-box", "grey-box", "white-box"):
            res, adapter, wall, timed_out, err = discover_one(spec, budget, mode=mode, seed=8100, timeout=timeout)
            if res is None:
                records.append({"id": spec["id"], "mode": mode, "status": "ERROR/TIMEOUT", "success": False, "wall": wall})
                continue
            sched = random_schedule(spec, 80, spec["seed"] + 910001)
            raw = evaluate_model(res.model, res.store, spec, sched, use_qualified=False)
            records.append({
                "id": spec["id"], "category": spec["category"], "kind": spec["kind"], "mode": mode,
                "status": getattr(res.model, "status", "UNKNOWN"), "success": bool(raw["complete"]),
                "accuracy_pct": pct(raw["matched"], raw["requested"]),
                "actions": res.metrics["total_actions"], "interactions": res.metrics["total_interactions"], "wall": wall,
            })
    summary = {
        "cases_per_mode": len(chosen),
        "modes": {m: {
            "success": sum(1 for r in records if r["mode"] == m and r.get("success")),
            "n": sum(1 for r in records if r["mode"] == m),
            "mean_actions": statistics.mean([r.get("actions", 0) for r in records if r["mode"] == m]),
            "mean_accuracy_pct": statistics.mean([r.get("accuracy_pct") or 0 for r in records if r["mode"] == m]),
        } for m in ("black-box", "grey-box", "white-box")},
        "note": "Phase 17 discovery never calls inspect(); modes are expected to be equivalent.",
        "records": records,
    }
    save("v2_modes.json", summary)
    print(json.dumps(summary["modes"], indent=1), flush=True)
    return summary


def part_budgets(budget_timeout=8.0):
    man = load_manifest()
    specs = man["environments"]
    # stratified 2 per category = 12 envs (using first two, includes real software)
    chosen = []
    for cat in sorted({s["category"] for s in specs}):
        chosen.extend([s for s in specs if s["category"] == cat][:2])
    budgets = [0, 1, 5, 10, 20, 50, 100, 250]
    records = []
    for strategy in ("hybrid", "random"):
        for b in budgets:
            for spec in chosen:
                res, adapter, wall, timed_out, err = discover_one(spec, b, strategy=strategy, seed=8200, timeout=budget_timeout if b >= 50 else 4.0)
                if res is None:
                    records.append({"strategy": strategy, "budget": b, "id": spec["id"], "category": spec["category"],
                                    "kind": spec["kind"], "timed_out": timed_out, "error": err,
                                    "success": False, "raw": None})
                    continue
                sched = random_schedule(spec, 80, spec["seed"] + 920001)
                raw = evaluate_model(res.model, res.store, spec, sched, use_qualified=False)
                qual = evaluate_model(res.model, res.store, spec, sched, use_qualified=True)
                records.append({
                    "strategy": strategy, "budget": b, "id": spec["id"], "category": spec["category"], "kind": spec["kind"],
                    "status": getattr(res.model, "status", "UNKNOWN"), "success": bool(raw["complete"]),
                    "actions": res.metrics["total_actions"], "interactions": res.metrics["total_interactions"],
                    "wall": wall, "raw": raw, "qualified": qual,
                })
            print(f"budgets {strategy} b={b} done", flush=True)
    summary = {"budgets": budgets, "cases_per_budget": len(chosen), "by_strategy_budget": {}, "records": records}
    for strategy in ("hybrid", "random"):
        summary["by_strategy_budget"][strategy] = {}
        for b in budgets:
            rs = [r for r in records if r["strategy"] == strategy and r["budget"] == b]
            succ = sum(1 for r in rs if r.get("success"))
            req = sum((r.get("raw") or {}).get("requested", 0) for r in rs)
            emitted = sum((r.get("raw") or {}).get("emitted", 0) for r in rs)
            matched = sum((r.get("raw") or {}).get("matched", 0) for r in rs)
            acc = sum((r.get("qualified") or {}).get("accepted_emitted", 0) for r in rs)
            accm = sum((r.get("qualified") or {}).get("accepted_matched", 0) for r in rs)
            summary["by_strategy_budget"][strategy][str(b)] = {
                "n": len(rs), "success": succ, "success_pct": pct(succ, len(rs)),
                "raw_accuracy_pct": pct(matched, req),
                "raw_coverage_pct": pct(emitted, req),
                "raw_hallucination_pct": pct(emitted - matched, emitted) if emitted else 0.0,
                "qualified_acceptance_coverage_pct": pct(acc, req),
                "qualified_accepted_accuracy_pct": pct(accm, acc) if acc else None,
                "qualified_silent_hallucination_pct": pct(acc - accm, acc) if acc else 0.0,
                "timeouts": sum(1 for r in rs if r.get("timed_out")),
                "mean_wall": statistics.mean([r.get("wall", 0) for r in rs]),
            }
    save("v2_budget_curve.json", summary)
    print(json.dumps(summary["by_strategy_budget"], indent=1)[:3500], flush=True)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("part", choices=["full", "modes", "budgets"])
    ap.add_argument("--budget", type=int, default=250)
    ap.add_argument("--timeout", type=float, default=18.0)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    if args.part == "full":
        part_full(budget=args.budget, timeout=args.timeout, limit=args.limit)
    elif args.part == "modes":
        part_modes()
    elif args.part == "budgets":
        part_budgets()
