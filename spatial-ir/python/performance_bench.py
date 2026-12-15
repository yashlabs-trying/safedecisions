"""Computational performance and economics measurements (CPU-only, headless)."""
import json, time, subprocess, statistics, re, os, sys, shutil
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "spatial-ir" / "raw"
SP = ROOT / "spatial-ir"
CORE_BENCH = SP / "target" / "release" / "core-bench"
RAPIER_BENCH = SP / "target" / "release" / "rapier-bench"
CLI = SP / "target" / "release" / "spatial-ir-cli"
RAPIER_SIM = SP / "target" / "release" / "rapier-sim"
WORLDS = SP / "benchmark" / "worlds"

def measure_cmd(cmd):
    t0=time.perf_counter()
    p=subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    elapsed=time.perf_counter()-t0
    if p.returncode != 0: raise RuntimeError(f"{cmd}: {p.stderr[:500]}")
    try: out=json.loads(p.stdout.strip().splitlines()[-1])
    except Exception: out={"raw":p.stdout[-500:]}
    return out, elapsed

def peak_rss_bytes(cmd):
    # /usr/bin/time -l reports maximum resident set size; on macOS in bytes.
    p=subprocess.run(["/usr/bin/time","-l"]+[str(c) for c in cmd], capture_output=True, text=True)
    m=re.search(r"(\d+)\s+maximum resident set size", p.stderr)
    if not m: return None
    val=int(m.group(1))
    return val  # bytes on macOS

def main():
    res={"environment":{"cpu":"Apple M5","memory_gb":16,"os":"macOS arm64","notes":"CPU-only, no GPU, no rendering, headless"}}
    # Core internal throughput on free fall and damped oscillator.
    core_trials=[]
    for name in ["core_free_fall_rk4","core_damped_underdamped","core_spring_harmonic"]:
        wpath=WORLDS/f"{name}.json"
        steps=100000
        trial=[]
        for _ in range(3):
            out, wall = measure_cmd([CORE_BENCH, wpath, steps])
            trial.append({"wall_s":wall, **out})
        best=min(trial, key=lambda x:x["steps_per_sec"])
        core_trials.append({"world":name,"steps":steps,"runs":len(trial),"best_steps_per_sec":max(t["steps_per_sec"] for t in trial),
                            "median_steps_per_sec":statistics.median(t["steps_per_sec"] for t in trial),
                            "parse_us":trial[0]["parse_us"],"validate_us":trial[0]["validate_us"],"compile_us":trial[0]["compile_us"],
                            "init_us":trial[0]["init_us"],"monitor_overhead_ratio":trial[0]["validation_overhead_ratio"],
                            "monitor_s":trial[0]["monitor_s"],"sim_s":trial[0]["sim_s"],"peak_rss_bytes":peak_rss_bytes([CORE_BENCH,wpath,steps])})
    res["core_internal"]=core_trials
    # Rapier native baseline vs Spatial IR Rapier backend.
    nsteps=50000; dt=0.002
    native_runs=[]
    for _ in range(3):
        out, wall = measure_cmd([RAPIER_BENCH,"native",nsteps,dt]); native_runs.append({"wall_s":wall,**out})
    batch_path=WORLDS/"rapier_bounce_apex.json"
    spatial_runs=[]
    for _ in range(3):
        out, wall = measure_cmd([RAPIER_BENCH,batch_path,nsteps,dt]); spatial_runs.append({"wall_s":wall,**out})
    res["rapier"]={
        "native_headless_bounce":{"steps":nsteps,"dt":dt,"median_steps_per_sec":statistics.median(r["steps_per_sec"] for r in native_runs),
                                   "best_steps_per_sec":max(r["steps_per_sec"] for r in native_runs),"build_s":native_runs[0]["build_s"],
                                   "peak_rss_bytes":peak_rss_bytes([RAPIER_BENCH,"native",nsteps,dt])},
        "spatial_ir_rapier_bounce":{"steps":nsteps,"dt":dt,"median_steps_per_sec":statistics.median(r["steps_per_sec"] for r in spatial_runs),
                                     "best_steps_per_sec":max(r["steps_per_sec"] for r in spatial_runs),"compile_s":spatial_runs[0]["compile_s"],
                                     "peak_rss_bytes":peak_rss_bytes([RAPIER_BENCH,batch_path,nsteps,dt])},
        "same_scene_comparison_note":"same bounce scene, both headless; Spatial IR adds JSON load, IR compile, mechanism/action machinery and validation checks" }
    # Spatial IR Rapier pendulum performance for comparison to MuJoCo.
    pend_runs=[]
    for _ in range(3):
        out, wall = measure_cmd([RAPIER_BENCH,WORLDS/"rapier_pendulum.json",50000,0.001]); pend_runs.append({"wall_s":wall,**out})
    res["rapier_pendulum"]={"steps":50000,"dt":0.001,"median_steps_per_sec":statistics.median(r["steps_per_sec"] for r in pend_runs),
                            "best_steps_per_sec":max(r["steps_per_sec"] for r in pend_runs),"compile_s":pend_runs[0]["compile_s"],
                            "peak_rss_bytes":peak_rss_bytes([RAPIER_BENCH,WORLDS/"rapier_pendulum.json",50000,0.001])}
    # MuJoCo headless native pendulum (same physical parameters).
    import mujoco, resource
    xml="""<mujoco model="pendulum"><option timestep="0.001" gravity="0 0 -9.81"/><worldbody>
    <body name="bob" pos="0 0 0"><joint name="hinge" type="hinge" axis="0 1 0" damping="0"/>
    <geom name="bob" type="sphere" size="0.1" mass="1.0" pos="0 0 -1.0" contype="0" conaffinity="0"/>
    </body></worldbody></mujoco>"""
    model=mujoco.MjModel.from_xml_string(xml); data=mujoco.MjData(model); data.qpos[0]=0.2; mujoco.mj_forward(model,data)
    t0=time.perf_counter()
    for _ in range(50000): mujoco.mj_step(model,data)
    sim_s=time.perf_counter()-t0
    res["mujoco_native_pendulum"]={"steps":50000,"dt":0.001,"sim_s":sim_s,"steps_per_sec":50000/sim_s,
                                   "self_peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                                   "note":"MuJoCo 4.1.0 Python binding, CPU, headless; includes Python loop overhead"}
    # Independent numerical reference: SciPy DOP853 on damped oscillator for comparable physical duration.
    from scipy.integrate import solve_ivp
    # Spatial IR core uniform dt=0.01 over 1000 s = 100,000 steps. Compare scipy solve_ivp fixed dense output.
    def rhs(t,y): return [y[1], -4*y[0] - 0.4*y[1]]
    t0=time.perf_counter(); sol=solve_ivp(rhs,(0,1000.0),[1.0,0.0],method="DOP853",rtol=1e-9,atol=1e-11); py_s=time.perf_counter()-t0
    res["scipy_reference"]={"physical_duration_s":1000.0,"solve_ivp_s":py_s,"adaptive_steps":len(sol.t),"function_evals":sol.nfev,
                            "note":"adaptive high-order reference; not equivalent fixed-step work, included as independent numerical baseline"}
    # OpenModelica availability check.
    omc=shutil.which("omc")
    res["openmodelica"]={"omc_available":bool(omc),"omc_path":omc,
                         "note":"omc not available on this macOS arm64 machine; native OpenModelica execution not performed"}
    # Scene import / load timings (process-level, includes interpreter/CLI startup).
    import tempfile
    usd=SP/"examples"/"scenes"/"sample.usda"; scen=SP/"examples"/"scenes"/"sample.scenic"
    def timed_cli(cmd, n=10):
        vals=[]
        for _ in range(n):
            t0=time.perf_counter(); p=subprocess.run([str(c) for c in cmd], capture_output=True); vals.append(time.perf_counter()-t0)
            if p.returncode!=0: raise RuntimeError(p.stderr[:300])
        return {"median_s":statistics.median(vals),"min_s":min(vals)}
    res["scene_import"]={
        "usda_import_cli_process":timed_cli([CLI,"import-usd",usd,"--world-out","/tmp/perf_w.json","--report-out","/tmp/perf_r.json"]),
        "scenic_subset_import_cli_process":timed_cli([CLI,"import-scenic",scen,"--seed","42","--world-out","/tmp/perf_sw.json","--report-out","/tmp/perf_sr.json"]),
        "example_world_reload_parse_compile_us":{"parse_us":core_trials[0]["parse_us"],"validate_us":core_trials[0]["validate_us"],"compile_us":core_trials[0]["compile_us"]},
    }
    # Discovery construction cost from sealed run.
    disc=json.load(open(OUT/"discovery_summary.json"))
    res["mechanism_discovery"]={"mean_discovery_s_b1000":disc["by_budget"]["1000"]["mean_discovery_s"],
                                 "total_samples_b1000":disc["by_budget"]["1000"]["total_samples"],
                                 "independent_trajectories_b1000":disc["by_budget"]["1000"]["independent_trajectories"],
                                 "supported_envs_b1000":disc["by_budget"]["1000"]["supported"]}
    # Branching performance (from branch bench outputs).
    res["branching"]={"core":json.load(open(OUT/"branch_core_results.json")),"rapier":json.load(open(OUT/"branch_rapier_results.json"))}
    # Cost per correct trajectory approximations.
    phy=json.load(open(OUT/"physics_bench_results.json"))
    res["economics"]={
        "physics_bench_scenarios_passed":phy["summary"]["passed"],
        "physics_bench_total_elapsed_s":phy["summary"]["elapsed_s"],
        "physics_bench_cost_per_correct_scenario_s":phy["summary"]["elapsed_s"]/max(phy["summary"]["passed"],1),
        "discovery_success_b1000":disc["by_budget"]["1000"]["discovered_within_tolerance"],
        "discovery_total_time_b1000_s":sum(r["discovery_elapsed_s"] for r in json.load(open(OUT/"discovery_results.json")) if r["budget"]==1000),
        "discovery_cost_per_success_s_b1000":sum(r["discovery_elapsed_s"] for r in json.load(open(OUT/"discovery_results.json")) if r["budget"]==1000)/max(disc["by_budget"]["1000"]["discovered_within_tolerance"],1),
        "note":"cost per correct trajectory here is benchmark wall time per passed scenario, not a fair cross-engine cost per trajectory"
    }
    (OUT/"performance_results.json").write_text(json.dumps(res,indent=2))
    print(json.dumps(res,indent=2)[:4000])

if __name__=="__main__":
    main()
