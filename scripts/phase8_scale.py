"""Rebuild dense Phase 7 inputs or bounded degree-8 graphs. Linux, one process per sample."""
import hashlib
import json
import os
from pathlib import Path
import random
import resource
import subprocess
import sys
import tempfile
import time

import phase5_common as p

OUT = p.ROOT / "reports/phase8/raw"


def build(n, dense):
    # Exactly the RNG sequence used by make_task(deploy), without its cubic edge scan.
    rng = random.Random(9000+n)
    task = dict(id=f"p7_profile_{n}", n=n, m=n, workloads=[f"w{i}" for i in range(n)],
                slots=[f"s{i}" for i in range(n)], deps={}, allowed={})
    for w in range(n):
        task["deps"][w] = [i for i in range(max(0,w-4),w) if rng.random() < .35]
        task["allowed"][w] = range(n) if dense else [(w+i)%n for i in range(8)]
    return task


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (3500*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (30,)*2)


def main(binary, tag):
    OUT.mkdir(exist_ok=True, parents=True)
    path = OUT / f"scale_{tag}.jsonl"
    done = {json.loads(x)["key"] for x in path.read_text().splitlines()} if path.exists() else set()
    with tempfile.TemporaryDirectory() as tmp, path.open("a") as log:
        spec = Path(tmp)/"case.json"
        for n in [10,50,100,250,500,1000,5000,10000]:
            dense = n <= 500
            if all(f"{n}-{i}" in done for i in range(5)):
                continue
            t = time.perf_counter()
            task = build(n,dense)
            with spec.open("w") as f:
                json.dump(p.spec_for(task),f,indent=2)
            build_ms = (time.perf_counter()-t)*1000
            digest = hashlib.sha256(spec.read_bytes()).hexdigest()
            for i in range(5):
                key=f"{n}-{i}"
                if key in done:
                    continue
                t=time.perf_counter()
                with (Path(tmp)/"result").open("w+") as out:
                    proc=subprocess.Popen([binary,"plan",spec,"--algo","astar","--budget","200000"],
                                           preexec_fn=limits, stdout=out)
                    _,status,ru=os.wait4(proc.pid,0)
                    proc.returncode=os.waitstatus_to_exitcode(status)
                    wall=(time.perf_counter()-t)*1000
                    out.seek(0)
                    ans=json.load(out) if not status else {}
                plan=ans.get("plan",[])
                row=dict(key=key,n=n,edges=n*(n if dense else 8),dense=dense,
                         sha256=digest,build_ms=build_ms,bytes=spec.stat().st_size,
                         exit=proc.returncode,wall_ms=wall,cpu_ms=1000*(ru.ru_utime+ru.ru_stime),
                         rss_kib=ru.ru_maxrss,plan_ms=ans.get("elapsed_ms"),
                         verify_ms=ans.get("plan_verification",{}).get("stats",{}).get("elapsed_ms"),
                         timings=ans.get("timings"),verified=p.replay(task,plan)[0],
                         plan_sha256=hashlib.sha256(json.dumps([plan,ans.get("action_ids")]).encode()).hexdigest())
                print(json.dumps(row),file=log,flush=True)
                print(key,round(wall,2),row["verified"],flush=True)
                if status:
                    break


if __name__=="__main__":
    main(*sys.argv[1:])
