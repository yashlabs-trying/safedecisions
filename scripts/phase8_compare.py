"""One-decision lookahead. Equivalent first-action branches, then the same UCS suffix.
Only cold-start topologies are cloned. A running process is never treated as a file.
"""
import copy
import json
from pathlib import Path
import resource
import shutil
import signal
import tempfile
import time

from phase8_run import RAW, domain
from phase8_run import fixture, invoke, perform, verify, require, timeout
from phase8_cases import case

CASES=(1,17,23,40,49)


def stats():
    own,child=(resource.getrusage(r) for r in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN))
    io=dict(line.split(": ") for line in Path("/proc/self/io").read_text().splitlines())
    return dict(cpu_ms=1000*(own.ru_utime+own.ru_stime+child.ru_utime+child.ru_stime),
                read_bytes=int(io["read_bytes"]),write_bytes=int(io["write_bytes"]),
                switches=own.ru_nvcsw+own.ru_nivcsw+child.ru_nvcsw+child.ru_nivcsw)


def solve(spec):
    r=invoke(spec,"plan","--algo","ucs","--budget","15000")
    require(r["found"] and r["plan_verification"]["verdict"]=="SAFE","no verified suffix")
    return r["plan"]


def explore(w, label, row):
    require(not w.children and not w.reservation,"live copy unsupported")
    original=w.fingerprint()
    with tempfile.TemporaryDirectory() as tmp:
        start=time.perf_counter()
        child=copy.copy(w)
        child.root=Path(tmp)/"snapshot"
        child.repo=child.root/"repo"
        child.children={}
        child.ports={}
        child.blocker=None
        try:
            shutil.copytree(w.root,child.root)
            if w.blocker:
                child.occupy()
            row["snapshot_ms"]+=1000*(time.perf_counter()-start)
            require(child.observe()==w.observe(),"copy differs")
            perform(child,label.removesuffix("()"))
            row["native_probes"]+=1
            state=child.observe()
        finally:
            child.close()
    require(w.fingerprint()==original,"leaked branch")
    return state


def compare(t,mode):
    row=dict(case=t["id"],domain=t["domain"],mode=mode,alternatives=[],native_probes=0,
             simulated_probes=0,snapshot_ms=0)
    with fixture(t) as w:
        usage=stats()
        begin=time.perf_counter()
        receipt=w.fingerprint()
        initial=w.observe()
        spec=domain(w,initial)
        prices={a["name"]+"()":a["cost"] for a in spec["actions"]}
        if mode=="A":
            plan=solve(spec)
        else:
            options = invoke(spec,"actions",*(["--simulate"] if mode=="C" else []))["actions"]
            ranked=[]
            for candidate in options:
                label=candidate["action"]
                if mode=="B":
                    state=explore(w,label,row)
                else:
                    require(not candidate["violations"],"unsafe preview")
                    state=initial|candidate["changed"]
                    row["simulated_probes"]+=1
                suffix=domain(w,state)
                suffix["horizon"]-=1
                trial=[label]+solve(suffix)
                cost=sum(prices[a] for a in trial)
                ranked.append((cost,trial))
                row["alternatives"].append(dict(action=label,state=state,cost=cost))
            plan=min(ranked)[1]
        row["planning_ms"]=1000*(time.perf_counter()-begin)
        row.update(plan=plan,cost=sum(prices[a] for a in plan))
        require(invoke(spec,"checkplan","--actions",";".join(plan))["verdict"]=="SAFE","plan check")
        for a in plan:
            require(receipt==w.fingerprint(),"drift")
            perform(w,a.removesuffix("()"))
            receipt=w.fingerprint()
        row["evidence"]=verify(w)
        row["native_ops"]=w.ops+row["native_probes"]
        row["wall_ms"]=1000*(time.perf_counter()-begin)
    row.update({k:v-usage[k] for k,v in stats().items()})
    row["child_rss_highwater_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return row


def main():
    signal.signal(signal.SIGALRM,timeout)
    path=RAW/"ablation.jsonl"
    done={(r["case"],r["mode"],r["repeat"]) for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    with path.open("a") as out:
        for rep in range(5):
            for i in CASES:
                t=case(i,78000+rep*100+i)
                for j in range(3):
                    mode="ABC"[(j+rep)%3]
                    if (i,mode,rep) in done:
                        continue
                    signal.alarm(45)
                    row=compare(t,mode)
                    signal.alarm(0)
                    row.update(repeat=rep,seed=t["seed"])
                    print(json.dumps(row),file=out,flush=True)
                print(rep,i,flush=True)


if __name__=="__main__":
    main()
