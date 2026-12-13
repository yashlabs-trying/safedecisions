"""Run with SD_BIN pointing at the candidate and SERIES at reports/phase10/raw."""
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

from phase9 import BIN, ROOT, RAW, build, p, rows
from phase8_cases import case
from phase8_run import timeout, require
from phase8_compare import compare, CASES

BASE = ROOT/"target/p9/rc"
assert RAW in (ROOT/"reports/phase10/raw",ROOT/"reports/phase10/raw/final")


def h(data):
    return hashlib.sha256(data).hexdigest()


def limits():
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(20,)*2)


def prepare(n,dense,compact,path):
    start=time.perf_counter()
    task=build(n,dense)
    if compact:
        spec=dict(version=1,slots=n,dependencies=list(task["deps"].values()),
                  compatibility="complete" if dense else dict(rows=list(task["allowed"].values())))
    else:
        spec=p.spec_for(task)
    built=time.perf_counter()
    with path.open("w") as stream:
        json.dump(spec,stream,**(dict(separators=(",",":")) if compact else dict(indent=2)))
    encoded=time.perf_counter()
    return task,path,1000*(built-start),1000*(encoded-built),h(path.read_bytes())


def generation():
    hashes={(x["n"],x["dense"],x["tag"]=="compact"):x["sha"]
            for x in map(json.loads,(RAW/"integration.jsonl").read_text().splitlines())}
    with tempfile.TemporaryDirectory() as tmp:
        def generate(job):
            n,dense,compact=job
            cpu=time.process_time()
            start=time.perf_counter()
            task,file,build_ms,encode_ms,digest=prepare(n,dense,compact,Path(tmp)/"input")
            cpu_ms=1000*(time.process_time()-cpu)
            require(digest==hashes[job],"changed benchmark")
            cmd=[BIN,"match",file] if compact else [BASE,"plan",file,"--algo","astar","--budget","200000"]
            output=subprocess.check_output(cmd,preexec_fn=limits,timeout=30)
            native_end=time.perf_counter()
            a=json.loads(output)
            require(a["found"] and a["plan_verification"]["verdict"]=="SAFE"
                    and p.replay(task,a["plan"])[0],"lifecycle replay")
            return dict(n=n,dense=dense,compact=compact,sha=digest,build_ms=build_ms,
                        encode_ms=encode_ms,bytes=file.stat().st_size,cpu_ms=cpu_ms,
                        lifecycle_ms=1000*(native_end-start),replayed_ms=1000*(time.perf_counter()-start))
        rows("generation",((f"{i}/{n}/{compact}",(n,dense,compact)) for i in range(5)
              for n,dense in [(500,True),(10000,False)] for compact in [True,False][::1 if i%2 else -1]),generate)


def profile():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        stats = folder/"time"
        prepared = {}
        def run(job):
            n,dense,tag=job
            compact=tag=="compact"
            key=(n,dense,compact)
            if key not in prepared:
                path=folder/str(compact)
                prepared[key]=prepare(n,dense,compact,path)
            task,path,build_ms,encode_ms,digest=prepared[key]
            cmd=[BIN,"match",path] if compact else [BASE if tag=="p9" else BIN,"plan",path,"--algo","astar","--budget","200000"]
            t=time.perf_counter()
            proc=subprocess.run(["/usr/bin/time","-o",stats,"-f","%U %S %M",*cmd],
                                preexec_fn=limits,capture_output=True,check=True,timeout=30)
            wall=(time.perf_counter()-t)*1000
            a=json.loads(proc.stdout)
            cpu,system,rss=map(float,stats.read_text().split())
            answer=a["plan"]
            require(a["found"] and a["plan_verification"]["verdict"]=="SAFE" and p.replay(task,answer)[0],
                    "invalid assignment")
            ids=[]
            for label in answer:
                w,s=p.parse(label)
                ids.append(w*(n if dense else 8)+task["allowed"][w].index(s))
            require(ids==a["action_ids"],"incorrect action identity")
            return dict(n=n,dense=dense,tag=tag,bytes=path.stat().st_size,sha=digest,
                        witness=h(json.dumps([answer,ids]).encode()),wall_ms=wall,rss_kib=rss,
                        build_ms=build_ms,encode_ms=encode_ms,cpu_ms=(cpu+system)*1000,
                        stages=a["timings"],solve_ms=a["elapsed_ms"],cost=len(answer),
                        verification_ms=a["plan_verification"]["stats"]["elapsed_ms"])
        for n in [10,50,100,250,500,1000,5000,10000]:
            for dense in [False,True]:
                prepared.clear()
                tags=["p9","verbose","compact"] if not dense or n<=500 else ["compact"]
                rows("integration",((f"{n}/{dense}/{rep}/{tag}",(n,dense,tag))
                     for rep in range(5) for tag in tags[::1 if rep%2==0 else -1]),run)
                print("integration",n,dense,flush=True)


def economics():
    def sample(job):
        i,mode,seed=job
        task=case(i,seed)
        # The benchmark has fixed, fully observed deterministic models and
        # nonnegative action costs. Direct UCS is sufficient for D.
        signal.alarm(45)
        try:
            result=compare(task,"A" if mode=="D" else mode)
        finally:
            signal.alarm(0)
        return result|dict(seed=seed,policy=mode)
    rows("economics",((f"{i}/{rep}/{mode}",(i,mode,78000+rep*100+i))
        for rep in range(5) for i in CASES for mode in ("ABCD"[rep%4:]+"ABCD"[:rep%4])),sample)


def bridge():
    domain=json.loads((ROOT/"tasks/health_00.json").read_text())
    request=dict(version=1,domain=domain,prefix=[1],alternatives=[[0],[1],[2],[3]])
    def trial(job):
        n,valid=job
        req=request|dict(alternatives=[[i%4] for i in range(n)])
        if not valid:
            req["prefix"]=[10000]
        start=time.perf_counter()
        data=json.dumps(req).encode()
        r=subprocess.run([ROOT/"target/p10/trajectory"],input=data,capture_output=True,
                         preexec_fn=limits,timeout=10,check=True)
        result=json.loads(r.stdout)
        elapsed=1000*(time.perf_counter()-start)
        if valid:
            require(result["status"]=="VERIFIED_SUCCESS" and len(result["alternatives"])==n,"batch")
            for j,row in enumerate(result["alternatives"]):
                require(row["steps"][0]["reward"]==(2 if j%4<2 else 1),"health mismatch")
        else:
            require(result["status"]!="VERIFIED_SUCCESS" and "alternatives" not in result,"unknown reward")
        return dict(n=n,valid=valid,ms=elapsed,bytes=len(data),result_bytes=len(r.stdout),
                    sha=h(data),status=result["status"],example=result if n==4 else None)
    rows("bridge",((f"{i}/{n}",(n,n!=0)) for i in range(5) for n in [0,1,4,64]),trial)


def reuse():
    with tempfile.TemporaryDirectory() as tmp:
        paths=[]
        for n,dense in [(500,True),(10000,False),(10000,True)]:
            t=build(n,dense)
            path=Path(tmp)/f"{n}-{dense}.json"
            path.write_text(json.dumps(dict(version=1,slots=n,dependencies=list(t["deps"].values()),
                compatibility="complete" if dense else dict(rows=list(t["allowed"].values()))),
                separators=(",",":")))
            paths.append(path)
        with (RAW/"reuse.jsonl").open("w") as stream:
            subprocess.run(["/usr/bin/time","-v","-o",RAW/"reuse-time.txt",ROOT/"target/p10/reuse",*paths],
                preexec_fn=limits,check=True,stdout=stream,timeout=30)


def health():
    def run(tag):
        binary=BASE if tag=="p9" else BIN
        r=subprocess.check_output([binary,"benchspec","tasks/health_00.json","--steps","100000","--reps","5"],timeout=30)
        return json.loads(r)|dict(tag=tag)
    rows("health",((f"{i}/{tag}",tag) for i in range(5) for tag in ["p9","p10"][::1 if i%2==0 else -1]),run)


if __name__=="__main__":
    signal.signal(signal.SIGALRM,timeout)
    for name in sys.argv[1:]:
        print(name,flush=True)
        {"generation":generation,"bridge":bridge,"reuse":reuse,"profile":profile,"economics":economics,"health":health}[name]()
