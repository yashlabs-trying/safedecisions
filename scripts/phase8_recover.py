"""Revalidate the unchanged suffix or delete completed steps once. Fall back to UCS."""
import json
import signal
import sqlite3
import time

from phase8_cases import case
from phase8_run import RAW, domain, fixture, inject, invoke, perform, require, timeout, verify

EVENTS={8:"ref",19:"db",31:"edit",32:"modify",21:"occupy",29:"exit",17:"failed_transaction",
        25:"capacity",41:"interrupt",48:"advance"}


def apply_event(w,event,plan):
    if event in ("ref","db","edit","exit"):
        inject(w,event)
    elif event=="modify":
        w.write("settings",w.target)
    elif event=="occupy":
        w.occupy()
    elif event=="capacity":
        w.capacity-=1
    elif event=="failed_transaction":
        # A committed link precedes a failed second transaction.
        w.migrate("link")
        try:
            w.migrate("fail")
        except sqlite3.IntegrityError:
            return
        raise AssertionError("failed to inject constraint error")
    elif event=="interrupt":
        for label in plan[:2]:
            perform(w,label.removesuffix("()"))
    elif event=="advance":
        w.write("manifest",w.target)
    else:
        raise ValueError(event)


def local(spec,old):
    # This reduction is specific to finite equality guards and constant writes.
    # The Rust replay is mandatory even if all changed facts seem unrelated.
    actions={a["name"]+"()":a for a in spec["actions"]}
    state={v["name"]:v["default"] for v in spec["variables"]}
    retained=[]
    for label in old:
        if label not in actions:
            return None
        changes={e["target"]:int(e["value"]) for e in actions[label]["effects"]}
        if all(state[k]==v for k,v in changes.items()):
            continue
        if any(state[k]!=int(x) for k,x in (p.split(" == ") for p in actions[label]["pre"])):
            return None
        retained.append(label)
        state.update(changes)
    if not retained:
        return None
    final=invoke(spec,"simulate","--actions",";".join(retained),"--steps",str(len(retained)))
    if final["final_state"]!=state or any(state[k]!=int(x) for k,x in
                                         (p.split(" == ") for p in spec["goal"].split(" && "))):
        return None
    return retained


def test(t,event,mode):
    with fixture(t) as w:
        receipt=w.fingerprint()
        original=domain(w,w.observe())
        result=invoke(original,"plan","--algo","ucs","--budget","15000")
        require(result["plan_verification"]["verdict"]=="SAFE","initial verification")
        old=result["plan"]
        apply_event(w,event,old)
        begin=time.perf_counter()
        updated=w.fingerprint()
        require(updated!=receipt,"stale receipt accepted")
        state=w.observe()
        spec=domain(w,state)
        row=dict(mode=mode,event=event,seed=t["seed"],old=old,previous=receipt,current=updated,
                 changed=[v["name"] for v in original["variables"] if state[v["name"]]!=v["default"]])
        plan=local(spec,old) if mode=="local" else None
        row["reused"]=plan is not None
        if plan is None:
            result=invoke(spec,"plan","--algo","ucs","--budget","15000")
            if not result["found"]:
                row.update(status="BOUNDED_INFEASIBLE" if result["complete"] else "SEARCH_EXHAUSTED",
                           recovery_ms=1000*(time.perf_counter()-begin))
                return row
            plan=result["plan"]
        require(invoke(spec,"checkplan","--actions",";".join(plan))["verdict"]=="SAFE","reverification")
        row.update(plan=plan,recovery_ms=1000*(time.perf_counter()-begin))
        for label in plan:
            require(updated==w.fingerprint(),"second drift")
            perform(w,label.removesuffix("()"))
            updated=w.fingerprint()
        row["evidence"]=verify(w)
        row["status"]="VERIFIED_SUCCESS"
        return row


if __name__=="__main__":
    signal.signal(signal.SIGALRM,timeout)
    path=RAW/"recovery.jsonl"
    done={(r["seed"],r["mode"]) for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    with path.open("a") as f:
        for rep in range(5):
            for i,event in EVENTS.items():
                seed=60100+100*rep+i
                for mode in (["local","full"] if rep%2 else ["full","local"]):
                    if (seed,mode) not in done:
                        signal.alarm(45)
                        row=test(case(i,seed),event,mode)
                        signal.alarm(0)
                        print(json.dumps(row),file=f,flush=True)
                print(rep,event,flush=True)
