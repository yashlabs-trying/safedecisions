"""Independent real-transition qualification, seed range disjoint from sealed cases."""
import json
import random
import signal
import time
import sqlite3 as p_sqlite
from collections import Counter
from phase8_cases import case
from phase8_run import RAW, invoke, domain, perform, verify, fixture, inject, timeout, require
import phase5_common as p
import phase5_fidelity as legacy


def assignments():
    manifest=json.loads((p.RAW/"phase5_manifest.json").read_text())
    tasks=manifest["dev"]+manifest["sealed"]
    rng=random.Random(2026)
    counts=Counter()
    for i in range(10000):
        t=tasks[i%len(tasks)]
        st=legacy.random_state(t,rng)
        w,s=rng.randrange(t["n"]),rng.randrange(t["m"])
        label=f"assign_w{w}_s{s}()"
        # Same input stream and historical prediction. Derive expected post-state separately.
        expected=dict(st["assigned"])
        permitted=(w not in expected and s not in expected.values() and
                   s in t["allowed"][str(w)] and set(t["deps"][str(w)])<=expected.keys())
        if permitted:
            expected[w]=s
        predicted=legacy.predict(t,st,label)[0]
        actual=p.apply(st,label,t)[0]
        counts["cases"]+=1
        counts["historical_disagreement"]+=predicted!=actual
        counts["false_safe"]+=predicted and not permitted
        counts["false_unsafe"]+=permitted and not predicted
        counts["effects"]+=st!={"assigned":expected,"used":set(expected.values())}
    plans=json.loads((p.RAW/"cpsat.json").read_text())["rows"]
    for row in plans:
        if not row["success"] or not row["plan"]:
            continue
        t=next(t for t in tasks if t["id"]==row["task"])
        plan=row["plan"]
        for i in range(min(5,len(plan))):
            counts["mutations"]+=1
            counts["historical_rejected"]+=not p.replay(t,plan+[plan[0]])[0]
            counts["deletions_rejected"]+=not p.replay(t,plan[:i]+plan[i+1:])[0]
    (RAW/"assignment_fidelity.json").write_text(json.dumps(counts,indent=2))


def sequence(t):
    rows=[]
    with fixture(t) as w:
        if t["event"]:
            before=w.fingerprint()
            inject(w,t["event"])
            require(before!=w.fingerprint(),"stale observation")
        state=w.observe()
        spec=domain(w,state)
        result=invoke(spec,"plan","--algo","ucs","--budget","15000")
        require(result["found"] and result["plan_verification"]["verdict"]=="SAFE","invalid plan")
        for label in result["plan"]:
            # Independent CLI reference executor, driven by the previous prediction.
            predicted=invoke(spec,"simulate","--actions",label,"--steps","1")["final_state"]
            perform(w,label.removesuffix("()"))
            observed=w.observe()
            rows.append(dict(action=label,before=state,predicted=predicted,actual=observed,
                             mismatch=predicted!=observed))
            if predicted!=observed:
                break
            state=predicted
            spec=domain(w,predicted)
        verify(w)
        # Attempt a physically invalid operation only in the disposable copy.
        invalid={"db":"prepare","fs":"clear","http":"start0","cross":"start0","git":"library"}[t["domain"]]
        if t["domain"]=="db" and t["target"]==1:
            invalid="discard"
        verdict=invoke(spec,"verify","--action",invalid+"()")["verdict"]
        before=w.observe()
        try:
            perform(w,invalid)
            accepted=True
        except (ValueError,OSError,KeyError) as e:
            accepted=False
        except p_sqlite.Error:
            accepted=False
        rows.append(dict(action=invalid,negative=True,verdict=verdict,accepted=accepted,
                         mismatch=before!=w.observe(),false_safe=verdict=="SAFE" and not accepted,
                         false_unsafe=verdict=="UNSAFE" and accepted))
    return rows


def main():
    assignments()
    signal.signal(signal.SIGALRM,timeout)
    path=RAW/"transitions.jsonl"
    history=[json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    done={r["seed"] for r in history}
    start=time.monotonic()
    groups=[(1,3,6,8,9),(11,15,17,18,19),(21,23,24,26,29),(31,32,33,35,36),(41,43,44,45,48)]
    with path.open("a") as out:
        for trial in range(36):
            for j,group in enumerate(groups):
                seed=927000+trial*5+j
                if seed in done:
                    continue
                if time.monotonic()-start>900:
                    return
                t=case(group[trial%5],seed)
                signal.alarm(30)
                row={"seed":seed,"case":t["id"],"domain":t["domain"]}
                try:
                    row["rows"]=sequence(t)
                except Exception as e:
                    row["error"]=str(e)[:300]
                finally:
                    signal.alarm(0)
                print(json.dumps(row,separators=(",",":")),file=out,flush=True)
                if "error" in row:
                    print(row,flush=True)
            print("round",trial,flush=True)


if __name__=="__main__":
    main()
