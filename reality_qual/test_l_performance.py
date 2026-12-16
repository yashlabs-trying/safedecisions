"""Test L: performance, latency and cost comparison against real execution."""
import json, os, resource, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path
from common import Driver, BIN, ROOT, save, stats, pct, SEED
from worlds import FSWorld, make_schedule, replay
from test_real_envs import RealFS


def timed_req(drv, req):
    t0 = time.perf_counter(); r = drv.request(req); return r, time.perf_counter() - t0


def main():
    out = {}
    # 1. Core benchmark suite (release build).
    t0 = time.perf_counter()
    p = subprocess.run([str(BIN), "bench", "--sizes", "100,1000,10000", "--batch", "1,10,100", "--reps", "3"],
                       cwd=ROOT, capture_output=True, text=True, timeout=120)
    out["core_bench_wall_s"] = time.perf_counter() - t0
    out["core_bench_rc"] = p.returncode
    if p.returncode == 0:
        bench = json.loads(p.stdout)
        out["core_bench_selected"] = []
        for row in bench.get("local", []):
            if row["batch"] in (1, 10, 100):
                out["core_bench_selected"].append(dict(
                    coupling="local", entities=row["n_entities"], batch=row["batch"],
                    compile_ms=row["compile_ms"], inc_ms_per_step=row["inc_ms_per_step"],
                    ref_ms_per_step=row["ref_ms_per_step"], speedup=row["speedup"],
                    inc_transitions_per_sec=row["inc_transitions_per_sec"],
                    fork_us=row["fork_us"], branch_memory_reduction=row["branch_memory_reduction"]))
        for row in bench.get("global", []):
            if row["n_entities"] == 10000 and row["batch"] == 1:
                out["core_bench_global_10k"] = dict(compile_ms=row["compile_ms"],
                                                    inc_ms_per_step=row["inc_ms_per_step"],
                                                    ref_ms_per_step=row["ref_ms_per_step"],
                                                    speedup=row["speedup"],
                                                    inc_transitions_per_sec=row["inc_transitions_per_sec"])
    # 2. Peak RSS of the release CLI on a bounded run.
    tp = subprocess.run(["/usr/bin/time", "-l", str(BIN), "bench", "--sizes", "1000", "--batch", "1", "--reps", "1"],
                        cwd=ROOT, capture_output=True, text=True, timeout=60)
    rss = None
    for line in tp.stderr.splitlines():
        if "maximum resident set size" in line:
            rss = int(line.split()[0])
    out["cli_bench_peak_rss_bytes"] = rss

    drv = Driver(); w = FSWorld()
    try:
        spec = w.spec("exact")
        # Single-transition interface latency (includes JSON, compile, IPC).
        singles = []
        for i in range(1200):
            _, dt = timed_req(drv, {"op": "run", "domain": spec, "trajectory": ["write(f0,1)"], "engine": "incremental"})
            singles.append(dt)
        out["single_request"] = stats(singles)
        out["single_request"]["transitions"] = len(singles)
        # Batched trajectory latency.
        batches = []
        traj = ["write(f0,1)"] * 100
        for i in range(120):
            r, dt = timed_req(drv, {"op": "run", "domain": spec, "trajectory": traj, "engine": "incremental"})
            assert r.get("ok") and len(r.get("steps", [])) == 100
            batches.append(dt)
        out["batch100_request"] = stats(batches)
        out["batch100_request"]["per_transition_ms"] = out["batch100_request"]["mean"] * 1000 / 100
        # Verification, branching, planning.
        ver = []; br = []; pl = []
        for i in range(300):
            _, dt = timed_req(drv, {"op": "verify", "domain": spec, "trajectory": ["write(f0,1)", "chmod_ro(f0)", "write(f0,1)"]})
            ver.append(dt)
        out["verify_request"] = stats(ver)
        for i in range(200):
            _, dt = timed_req(drv, {"op": "branch", "domain": spec, "prefix": ["write(f0,1)", "chmod_ro(f0)"],
                                    "alternatives": [["chmod_rw(f0)"], ["write(f0,1)"], ["delete(f0)"], ["write(f1,2)"]]})
            br.append(dt)
        out["branch_request"] = stats(br)
        pspec = {"name": "rq_perf_plan", "version": 1,
                 "variables": [{"name": "x", "kind": "state", "type": "int", "default": 0, "min": 0, "max": 100000}],
                 "actions": [{"name": "inc", "effects": [{"target": "x", "value": "x + 1"}]}],
                 "goal": "x >= 12", "horizon": 12}
        for i in range(200):
            _, dt = timed_req(drv, {"op": "plan", "domain": pspec, "algorithm": "ucs", "horizon": 12, "budget": 10000})
            pl.append(dt)
        out["plan_request"] = stats(pl)
        # 3. Simulation vs direct real execution for FS (10k simulated, 1k real).
        sched = make_schedule(w, 10000, SEED + 5)
        t = time.perf_counter()
        r = drv.request({"op": "run", "domain": spec, "trajectory": sched, "engine": "incremental"})
        sim_wall = time.perf_counter() - t
        assert r.get("ok") and len(r.get("steps", [])) == 10000
        out["sim_fs_10000"] = dict(wall_s=sim_wall, transitions=10000, transitions_per_sec=10000 / sim_wall)
        # Real FS operations using the independent adapter.
        env = RealFS(); t = time.perf_counter(); count = 0
        try:
            for i in range(250):
                env.step("write(f0,1)"); count += 1
                env.step("chmod_ro(f0)"); count += 1
                try: env.step("write(f0,1)")
                except Exception: pass
                count += 1
                env.step("chmod_rw(f0)"); count += 1
                env.step("delete(f0)"); count += 1
        finally:
            env.close()
        real_wall = time.perf_counter() - t
        out["real_fs_attempts"] = dict(wall_s=real_wall, requested_ops=count,
                                       per_op_us=real_wall / count * 1e6)
        # Real SQLite operations.
        from test_real_envs import RealSQLite
        env = RealSQLite(); t = time.perf_counter(); nops = 0
        try:
            for i in range(200):
                env.step(f"add(i{i%3},{i%4})"); nops += 1
                env.step(f"set_qty(i{i%3},{(i+1)%4})"); nops += 1
                env.step(f"remove(i{i%3})"); nops += 1
        finally:
            env.close()
        sql_wall = time.perf_counter() - t
        out["real_sqlite"] = dict(wall_s=sql_wall, ops=nops, per_op_us=sql_wall / nops * 1e6)
        out["comparison"] = dict(
            fs_real_per_op_us=out["real_fs_attempts"]["per_op_us"],
            fs_sim_per_transition_us=sim_wall / 10000 * 1e6,
            fs_speedup_ignoring_modeling=(out["real_fs_attempts"]["per_op_us"] / (sim_wall / 10000 * 1e6)),
        )
    finally:
        drv.close()
    save("test_l_performance.json", out)
    print(json.dumps({k: v for k, v in out.items() if k not in ("core_bench_selected",)}, indent=1))


if __name__ == "__main__":
    main()
