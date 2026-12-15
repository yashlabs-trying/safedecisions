"""Independent economics and ablation measurements for Phase 17-Q."""
from __future__ import annotations
import copy, json, math, random, resource, statistics, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qualification.bench_v2 import V2World, BenchAdapter
from qualification.evaluate_v2 import discover_one, truth_trajectory, random_schedule, evaluate_model, save, wilson, pct
from phase17.adapters import corrupt_model
from phase17.discovery import discover_environment
from phase17.engine import NativeDriver, DEFAULT_DRIVER
from phase17.uncertainty import QualifiedSimulator
from phase17.model import UnknownModel
RAW = ROOT / "reports" / "phase17-qualification" / "raw"
MANIFEST = json.loads((ROOT / "qualification/benchmark_v2_manifest.json").read_text())
SPECS = MANIFEST["environments"]

def find_spec(kind, idx=0):
    return [s for s in SPECS if s["kind"] == kind][idx]

def sim_cost(model, spec, n_traj, steps=80, seed=1234):
    # Prebuild action schedules and initial observed state; avoid truth generation in timed region.
    sched0 = random_schedule(spec, steps, spec["seed"] + seed)
    w = V2World(copy.deepcopy(spec)); w.params.pop("_draws", None); w.params["_step_n"] = 0
    init = tuple(w.observe(w.initial_full()))
    model.compile_python()
    t0 = time.perf_counter(); c0 = time.process_time()
    # For n_traj, repeat schedules with varied seeds/actions but reuse prebuilt base pattern shifted.
    for n in range(n_traj):
        st = init
        sched = sched0 if n == 0 else sched0  # same workload per trajectory; state evolves
        for a in sched:
            out = model.step(st, a)
            st = tuple(out.state) if out.state is not None else st
    wall = time.perf_counter() - t0; cpu = time.process_time() - c0
    return {"n_trajectories": n_traj, "steps_per_trajectory": steps, "total_predictions": n_traj * steps,
            "wall_seconds": wall, "cpu_seconds": cpu, "transitions_per_sec": (n_traj * steps) / max(1e-12, wall),
            "per_trajectory_ms": wall / max(1, n_traj) * 1000}

def direct_env_cost(spec, n_traj, steps=80):
    w = V2World(copy.deepcopy(spec)); sched0 = random_schedule(spec, steps, spec["seed"] + 4321)
    t0 = time.perf_counter(); c0 = time.process_time()
    for n in range(n_traj):
        w = V2World(copy.deepcopy(spec)); w.params.pop("_draws", None); w.params["_step_n"] = 0
        full = w.initial_full()
        for a in sched0:
            ns, ok = w.step(full, a)
            if ok: full = ns
            obs = w.observe(full); _ = (w.reward(full), w.terminated(full), w.invariants(full))
    wall = time.perf_counter() - t0; cpu = time.process_time() - c0
    return {"n_trajectories": n_traj, "steps_per_trajectory": steps, "total_steps": n_traj * steps,
            "wall_seconds": wall, "cpu_seconds": cpu, "steps_per_sec": (n_traj * steps) / max(1e-12, wall),
            "per_trajectory_ms": wall / max(1, n_traj) * 1000}

def part_economics():
    targets = [find_spec("resource_gate", 0), find_spec("sqlite_trigger", 0), find_spec("filesystem_real", 0), find_spec("sqlite_unique", 0)]
    records = []
    driver = NativeDriver() if Path(DEFAULT_DRIVER).exists() else None
    try:
        for spec in targets:
            idx = SPECS.index(spec)
            t0 = time.perf_counter(); rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            res, ad, wall, to, err = discover_one(spec, 250, seed=7000 + idx, timeout=20)
            rss1 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            if res is None:
                records.append({"id": spec["id"], "kind": spec["kind"], "discovery_failed": True, "error": err or "timeout"}); continue
            model = res.model
            sched = random_schedule(spec, 80, spec["seed"] + 980001)
            raw = evaluate_model(model, res.store, spec, sched, use_qualified=False)
            # native compile timing/warm
            native_info = None
            if driver is not None and not isinstance(model, UnknownModel) and getattr(model, "status", "") != "UNKNOWN":
                try:
                    spec_ir = model.compile_graph_ir(); t1 = time.perf_counter(); comp = driver.compile(spec_ir); compile_ms = (time.perf_counter() - t1) * 1000
                    # run 1000 repeated steps via driver on a 100-step schedule to measure wrapper throughput
                    long_actions = random_schedule(spec, 100, spec["seed"] + 980002)
                    t2 = time.perf_counter(); nr = driver.run(spec_ir, long_actions, engine="incremental"); native_wall = time.perf_counter() - t2
                    native_info = {"compile_ok": comp.get("ok"), "compile_ms": compile_ms, "run_ok": nr.get("ok"),
                                   "steps": len(nr.get("states", [])) - 1 if nr.get("states") else 0,
                                   "wall_seconds": native_wall,
                                   "transitions_per_sec": (len(nr.get("states", [])) - 1) / max(1e-12, native_wall) if nr.get("ok") else None}
                except Exception as exc:
                    native_info = {"error": f"{type(exc).__name__}: {exc}"}
            # simulation costs measured on true workloads 1,10,100 for Python model; larger extrapolated from 100
            sim = {}
            for n in (1, 10, 100):
                sim[str(n)] = sim_cost(model, spec, n, steps=80)
            per_traj_sim_s = sim["100"]["wall_seconds"] / 100
            for n in (1000, 10000):
                sim[str(n)] = {"n_trajectories": n, "steps_per_trajectory": 80, "total_predictions": n * 80,
                               "extrapolated": True, "wall_seconds": per_traj_sim_s * n,
                               "per_trajectory_ms": per_traj_sim_s * 1000,
                               "transitions_per_sec": 80 / max(1e-12, per_traj_sim_s)}
            direct = {}
            for n in (1, 10, 100):
                direct[str(n)] = direct_env_cost(spec, n, steps=80)
            per_traj_direct_s = direct["100"]["wall_seconds"] / 100
            for n in (1000, 10000):
                direct[str(n)] = {"n_trajectories": n, "steps_per_trajectory": 80, "total_steps": n * 80,
                                  "extrapolated": True, "wall_seconds": per_traj_direct_s * n,
                                  "per_trajectory_ms": per_traj_direct_s * 1000}
            # break-even if direct per traj > sim per traj
            discovery_wall = wall
            if per_traj_direct_s > per_traj_sim_s:
                breakeven = discovery_wall / (per_traj_direct_s - per_traj_sim_s)
            else:
                breakeven = None
            records.append({
                "id": spec["id"], "kind": spec["kind"], "category": spec["category"],
                "model_success_80": bool(raw["complete"]), "status": getattr(model, "status", "UNKNOWN"),
                "discovery": {"wall_seconds": wall, "actions": res.metrics["total_actions"], "interactions": res.metrics["total_interactions"],
                              "evidence_records": res.metrics["evidence_records"], "rss_delta_bytes": max(0, rss1 - rss0), "peak_rss_bytes": rss1},
                "native": native_info,
                "simulation": sim, "direct_environment": direct,
                "per_trajectory_sim_s": per_traj_sim_s, "per_trajectory_direct_s": per_traj_direct_s,
                "cold_start_s": discovery_wall + (sim["1"]["wall_seconds"]),
                "breakeven_trajectories": breakeven,
                "maximum_end_to_end_speedup_amortized": (per_traj_direct_s / max(1e-12, per_traj_sim_s)) if per_traj_direct_s > per_traj_sim_s else None,
                "cost_per_correct_trajectory_80_cold_s": (discovery_wall + per_traj_sim_s) if raw["complete"] else None,
            })
            print("econ", spec["id"], "success80", raw["complete"], "sim_ms", round(per_traj_sim_s*1000,3), "direct_ms", round(per_traj_direct_s*1000,3), "breakeven", breakeven, flush=True)
    finally:
        if driver: driver.close()
    save("v2_economics.json", {"records": records})
    print(json.dumps([{k: r.get(k) for k in ("id","model_success_80","status","per_trajectory_sim_s","per_trajectory_direct_s","breakeven_trajectories","maximum_end_to_end_speedup_amortized","cold_start_s")} for r in records], indent=1))

def part_ablation():
    # subset stratified 2 per category
    chosen=[]
    for cat in sorted({s["category"] for s in SPECS}):
        chosen.extend([s for s in SPECS if s["category"]==cat][:2])
    records=[]
    for spec in chosen:
        idx=SPECS.index(spec)
        sched=random_schedule(spec,80,spec["seed"]+990001)
        for refine in (True,False):
            res,ad,wall,to,err=discover_one(spec,120,seed=7300+idx,timeout=10,refine=refine)
            if res is None:
                records.append({"id":spec["id"],"category":spec["category"],"refine":refine,"status":"ERROR/TIMEOUT","success":False}); continue
            raw=evaluate_model(res.model,res.store,spec,sched,use_qualified=False)
            qual=evaluate_model(res.model,res.store,spec,sched,use_qualified=True)
            # alternatives-stripped surrogate: copy model, clear alternatives, validate metadata unchanged
            m2=copy.deepcopy(res.model); m2.metadata["validated"]=res.model.metadata.get("validated",False)
            if hasattr(m2,'actions'):
                for r in m2.actions.values(): r.alternatives={}
            m2.compile_python()
            qual_noalt=evaluate_model(m2,res.store,spec,sched,use_qualified=True)
            records.append({"id":spec["id"],"category":spec["category"],"kind":spec["kind"],"refine":refine,
                            "status":getattr(res.model,'status','UNKNOWN'),"success":bool(raw['complete']),
                            "actions":res.metrics['total_actions'],"interactions":res.metrics['total_interactions'],"wall":wall,
                            "raw_accuracy_pct":pct(raw['matched'],raw['requested']),"raw_complete":raw['complete'],
                            "qualified_accuracy_pct":pct(qual['accepted_matched'],qual['accepted_emitted']) if qual['accepted_emitted'] else None,
                            "qualified_coverage_pct":pct(qual['accepted_emitted'],qual['requested']),
                            "qualified_silent_hallucination_pct":qual['silent_hallucination_pct'],
                            "qualified_noalt_accuracy_pct":pct(qual_noalt['accepted_matched'],qual_noalt['accepted_emitted']) if qual_noalt['accepted_emitted'] else None,
                            "qualified_noalt_coverage_pct":pct(qual_noalt['accepted_emitted'],qual_noalt['requested']),
                            "qualified_noalt_silent_pct":qual_noalt['silent_hallucination_pct']})
    def agg(rs):
        n=len(rs); rawm=sum(r.get('raw_accuracy_pct',0) or 0 for r in rs)
        return {"n":n,"success":sum(1 for r in rs if r.get('success')),
                "mean_raw_accuracy":statistics.mean([r.get('raw_accuracy_pct',0) or 0 for r in rs]) if rs else None,
                "mean_qualified_coverage":statistics.mean([r.get('qualified_coverage_pct',0) or 0 for r in rs]) if rs else None,
                "mean_qualified_accuracy":statistics.mean([r.get('qualified_accuracy_pct') or 0 for r in rs]) if rs else None,
                "mean_qualified_silent":statistics.mean([r.get('qualified_silent_hallucination_pct',0) or 0 for r in rs]) if rs else None,
                "mean_actions":statistics.mean([r.get('actions',0) for r in rs]) if rs else None,
                "mean_wall":statistics.mean([r.get('wall',0) for r in rs]) if rs else None}
    # uncertainty on/off and alternatives on/off over all records where models exist
    valid=[r for r in records if 'raw_accuracy_pct' in r]
    summary={
        "matched_cases":len(chosen),"budget_per_case":120,
        "ablations":{
            "C_deterministic_no_refine":agg([r for r in records if r.get('refine') is False]),
            "E_with_CEGIS_refinement_and_probing":agg([r for r in records if r.get('refine') is True]),
            "uncertainty_boundary_raw_vs_qualified":{
                "raw": {"mean_accuracy":statistics.mean([r['raw_accuracy_pct'] for r in valid]) if valid else None,
                        "complete":sum(1 for r in valid if r['raw_complete']),"coverage":100.0},
                "qualified": {"mean_accuracy":statistics.mean([r['qualified_accuracy_pct'] or 0 for r in valid]) if valid else None,
                              "mean_coverage":statistics.mean([r['qualified_coverage_pct'] for r in valid]) if valid else None,
                              "mean_silent":statistics.mean([r['qualified_silent_hallucination_pct'] or 0 for r in valid]) if valid else None}},
            "competing_hypotheses_cleared_surrogate":{
                "retained_coverage":statistics.mean([r.get('qualified_coverage_pct',0) or 0 for r in valid]) if valid else None,
                "cleared_coverage":statistics.mean([r.get('qualified_noalt_coverage_pct',0) or 0 for r in valid]) if valid else None,
                "retained_accuracy":statistics.mean([r.get('qualified_accuracy_pct') or 0 for r in valid]) if valid else None,
                "cleared_accuracy":statistics.mean([r.get('qualified_noalt_accuracy_pct') or 0 for r in valid]) if valid else None,
                "note":"surrogate clears alternatives after learning; not equivalent to disabling during discovery"},
            "active_vs_random": {"note":"from v2_budget_curve.json at budget 250"},
            "adapter_validation_disabled": {"status":"BLOCKED","reason":"discover_environment has no adapter-validation hook/flag; phase17 adapter auditor is a separate module not integrated into construction"},
            "transfer_disabled": {"status":"BLOCKED","reason":"RuleLibrary/transfer is not integrated into discover_environment; no config flag"},
            "correction_disabled": {"status":"BLOCKED","reason":"DriftMonitor/repair is not integrated into discovery; no config flag"},
        },
        "records":records,
    }
    save("v2_ablation.json",summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='records'},indent=1)[:4000])

if __name__=="__main__":
    import sys
    w=sys.argv[1] if len(sys.argv)>1 else "all"
    if w in ("all","economics"): part_economics()
    if w in ("all","ablation"): part_ablation()
