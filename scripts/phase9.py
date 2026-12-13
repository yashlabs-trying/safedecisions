"""WSL qualification entry point. Run from repo root with a trusted, absolute SD_BIN."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile
import time

import phase8b_audit as audit

ROOT = audit.ROOT
OUT = ROOT / "reports/phase9"
RAW = OUT / os.getenv("SERIES", "raw")
RAW.mkdir(exist_ok=True, parents=True)
audit.RAW = RAW
import phase8b_retest as legacy
from phase8_run import BIN, require
from phase8_scale import build, p


def rows(name, jobs, measure):
    path = RAW / (name + ".jsonl")
    done = {json.loads(s)["key"] for s in path.read_text().splitlines()} if path.exists() else set()
    with path.open("a") as log:
        for key, item in jobs:
            if key in done:
                continue
            t = time.monotonic()
            result = measure(item)
            print(json.dumps(dict(key=key, duration_ms=(time.monotonic()-t)*1000, **result)),
                  file=log, flush=True)


def profile(paired):
    # Input prepared once per size, outside native wall time. GNU time waits for
    # the exec'd process so its high-water mark excludes the Python generator.
    sizes = [10, 50, 100, 250, 500, 1000, 5000, 10000] if paired else [50, 500]
    with tempfile.TemporaryDirectory() as tmp:
        spec = Path(tmp) / "domain.json"
        stats = Path(tmp) / "stats"
        last = None
        def sample(job):
            nonlocal last
            dense, n, binary = job
            degree = n if dense else 8
            if degree*n > 300000:
                return dict(n=n, dense=dense, status="RESOURCE_EXHAUSTED", edges=n*n,
                            reason="generator edge budget", binary=binary.name)
            if last is None or last[:2] != (dense, n):
                t = time.perf_counter()
                task = build(n, dense)
                with spec.open("w") as f:
                    json.dump(p.spec_for(task), f, indent=2)
                elapsed = 1000*(time.perf_counter()-t)
                last = dense, n, task, elapsed, hashlib.sha256(spec.read_bytes()).hexdigest()
            _, _, task, elapsed, digest = last
            def limit():
                for k,v in [(resource.RLIMIT_AS, 1024**3), (resource.RLIMIT_CPU, 20)]:
                    resource.setrlimit(k, (v, v))
            start = time.perf_counter()
            proc = subprocess.run(["/usr/bin/time","-o",stats,"-f","%U %S %M %I %O",binary,
                                   "plan",spec,"--algo","astar","--budget","200000"],
                                  preexec_fn=limit, capture_output=True, timeout=30)
            wall = 1000*(time.perf_counter()-start)
            user, system, rss, reads, writes = map(float, stats.read_text().splitlines()[-1].split())
            a = json.loads(proc.stdout) if proc.returncode == 0 else {}
            plan = a.get("plan", [])
            good = a.get("plan_verification",{}).get("verdict")=="SAFE" and p.replay(task,plan)[0]
            return dict(n=n, dense=dense, binary=binary.name, edges=n*degree, bytes=spec.stat().st_size,
                        build_ms=elapsed, sha256=digest, exit=proc.returncode, wall_ms=wall,
                        cpu_ms=1000*(user+system), rss_kib=rss, read_blocks=reads, write_blocks=writes,
                        timings=a.get("timings"), plan_ms=a.get("elapsed_ms"), states=a.get("unique_states"),
                        verify_ms=a.get("plan_verification",{}).get("stats",{}).get("elapsed_ms"),
                        verified=good, plan_sha=hashlib.sha256(json.dumps([plan,a.get("action_ids")]).encode()).hexdigest())
        binaries = [ROOT/"target/p9/base", BIN] if paired else [BIN]
        rows("scale", ((f"{d}/{n}/{i}/{b.name}",(d,n,b)) for n in sizes for d in (False,True)
                       for i in range(1 if d and n*n>300000 else 5)
                       for b in binaries[::1 if i%2==0 else -1]), sample)


def probes():
    domain = dict(name="probe", variables=[dict(name="x", type="int",default=2**53+1)],
                  actions=[dict(name="go")], invariants=["x != 9007199254740992.0"])
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)/"input"
        results = {}
        for key, change in [
            ("precision",{}), ("bounds",dict(variables=[dict(name="x", type="int", default=2**53+1,max=2**53)])),
            ("aggregate",dict(max_ground_actions=1,actions=[dict(name="a"),dict(name="b")])),
            ("duplicate_action",dict(actions=[dict(name="a")]*2)),
            ("duplicate_enum",dict(enums=dict(T=["v","v"]))),
            ("duplicate_map",dict(constants=dict(k=2)))]:
            body = json.dumps(domain | change).replace('"k": 2','"k":1,"k":2')
            source.write_text(body)
            args = ["checkplan",source,"--actions","go()"] if key=="precision" else ["compile",source,"--json"]
            r = subprocess.run([BIN,*args], capture_output=True, text=True,timeout=5)
            results[key] = dict(input=body, exit=r.returncode, stdout=r.stdout, stderr=r.stderr)
        (RAW/"probes.json").write_text(json.dumps(results,indent=2))


def matched(task):
    # Unit costs make every feasible assignment optimal. These generated
    # dependency DAGs can be ordered independently of their assignment.
    from graphlib import TopologicalSorter
    from ortools.graph.python.linear_sum_assignment import SimpleLinearSumAssignment
    start = time.perf_counter()
    order = list(TopologicalSorter(dict(enumerate(task["deps"]))).static_order())
    solver = SimpleLinearSumAssignment()
    for i, slots in enumerate(task["allowed"]):
        for j in slots:
            solver.add_arc_with_cost(i, j, 1)
    begin = time.perf_counter()
    require(solver.solve()==solver.OPTIMAL,"solver")
    end = time.perf_counter()
    plan = [f"assign_w{i}_s{solver.right_mate(i)}" for i in order]
    require(len(set(solver.right_mate(i) for i in order))==len(order),"assignment")
    return dict(plan=plan,solve_ms=(end-begin)*1000,warm_ms=(time.perf_counter()-start)*1000)


def solver_samples():
    def trial(job):
        n, cold = job
        t = build(n,True)
        if cold:
            begin = time.perf_counter()
            payload = json.dumps(dict(allowed=[list(v) for v in t["allowed"].values()],
                                      deps=list(t["deps"].values())))
            cmd = "import json,sys;from phase9 import matched;print(json.dumps(matched(json.load(sys.stdin))))"
            proc = subprocess.run([sys.executable,"-c",cmd],cwd=ROOT/"scripts",input=payload,
                                  text=True,timeout=20,capture_output=True,check=True)
            result = json.loads(proc.stdout)
            result["cold_ms"] = (time.perf_counter()-begin)*1000
        else:
            result = matched(dict(allowed=list(t["allowed"].values()),deps=list(t["deps"].values())))
        require(p.replay(t,result.pop("plan"))[0],"invalid assignment")
        return dict(n=n,cold=cold,**result)
    rows("solver",((f"{n}/{i}/{cold}",(n,cold)) for n in [10,50,100,250,500]
                   for i in range(5) for cold in (True,False)),trial)


def main():
    signal.signal(signal.SIGALRM, legacy.engineering.timeout)
    for section in sys.argv[1:]:
        print(section, flush=True)
        if section=="inventory":
            audit.measure("inventory", ROOT/"target/phase9-reference" if RAW.name=="baseline" else ROOT, BIN)
            audit.sbom()
            import phase8b_dependencies
            phase8b_dependencies.main()
            probes()
        elif section=="solver":
            solver_samples()
        elif section=="profile":
            profile(RAW.name=="raw")
        elif section in ("security","isolation","stress","limits","drift","fresh","soak","pipeline"):
            import phase9_cases
            phase9_cases.run(section, rows)
        else:
            sys.argv[1:] = [section]
            legacy.main()


if __name__=="__main__":
    main()
