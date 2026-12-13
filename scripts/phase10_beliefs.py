"""Shadow-only fact and cost validation. No prediction here grants permission."""
from dataclasses import dataclass, asdict
import json
from pathlib import Path
import statistics
import time

from phase8_cases import case
from phase8_run import fixture, domain, invoke, perform, verify, inject, require
from phase8_world import request
from phase9 import rows, RAW, ROOT

@dataclass
class Fact:
    value: object
    source: str
    observed_ns: int
    generation: str
    state: str = "observed"

    def current(self, generation):
        if self.generation!=generation:
            self.state="invalidated"
        return self.value if self.state=="observed" else None


def read_duration(w):
    t=time.monotonic()
    actual=w.observe()
    return actual,1000*(time.monotonic()-t)


def trial(job):
    i,rep=job
    seed=1030000+rep*100+i
    task=case(i,seed)
    task["tenants"]=20+rep
    task["event"]=None
    with fixture(task) as w:
        old,ms=read_duration(w)
        fact=Fact(old,w.domain,time.monotonic_ns(),w.fingerprint())
        if i==8:
            inject(w,"ref")
        elif i==36:
            inject(w,"edit")
        elif i==29:
            inject(w,"exit")
        elif i==17:
            inject(w,"db")
        state,refresh=read_duration(w)
        generation=w.fingerprint()
        stale=fact.current(generation) is None
        spec=domain(w,state)
        t=time.monotonic()
        answer=invoke(spec,"plan","--algo","ucs","--budget","15000")
        require(answer["plan_verification"]["verdict"]=="SAFE","plan")
        plan_ms=1000*(time.monotonic()-t)
        history=[]
        for label in answer["plan"]:
            predicted=invoke(domain(w,state),"simulate","--actions",label,"--steps","1")["final_state"]
            require(w.fingerprint()==generation,"external change")
            t=time.monotonic()
            perform(w,label.removesuffix("()"))
            elapsed=1000*(time.monotonic()-t)
            actual,observe_ms=read_duration(w)
            require(predicted==actual,"unexplained model change")
            history.append(dict(action=label,elapsed_ms=elapsed,observe_ms=observe_ms,
                                changed=[k for k in actual if actual[k]!=state[k]]))
            state=actual
            generation=w.fingerprint()
        evidence=verify(w)
        return dict(seed=seed,domain=w.domain,stale=stale,prior=asdict(fact),refresh_ms=refresh,
                    observe_ms=ms,planning_ms=plan_ms,actions=history,evidence=evidence)


def service(job):
    rep,condition=job
    # Ready checks are local. Invoice requests also check direct dependencies.
    # Hold out different topology sizes and ports. Each test controls one failing node.
    seed=1040000+rep*10+condition
    task=case(29,seed)
    task["parents"]=[[]]+[[i-1] for i in range(1,5+rep%3)]
    task["capacity"]=task["running"]=len(task["parents"])
    with fixture(task) as w:
        index=task["running"]-1
        port=w.ports[index]
        before=Fact(bool(request(port,"/invoice")),"invoice",time.monotonic_ns(),w.fingerprint())
        if condition:
            (w.root/f"fault{index-condition+1}").touch()
        start=time.monotonic()
        current=w.fingerprint()
        local=bool(request(port,"/ready"))
        parents=[bool(request(w.ports[j],"/ready")) for j in w.parents[index]]
        ms=1000*(time.monotonic()-start)
        old=before.value
        before.current(current)
        candidate=local and all(parents)
        actual=bool(request(port,"/invoice"))
        # Roll the transient fault back and verify the environment independently.
        if condition:
            (w.root/f"fault{index-condition+1}").unlink()
        verify(w)
        return dict(seed=seed,split="discovery" if rep<2 else "validation" if rep<5 else "holdout",
                    fault=condition,prior=asdict(before),generation=current,dependencies=w.parents[index],
                    frozen=old,refresh=local,candidate=candidate,actual=actual,parents=parents,
                    discrepancy="missing dependency" if local!=actual else "stale" if old!=actual else None,
                    observation_ms=ms)


def config_effect(rep):
    # Inject a mistaken client assumption in a shadow prediction only.
    # Actual execution always follows the independently verified domain.
    seed=1050000+rep
    task=case(31,seed)
    task.update(target=1 if rep%2 else 2,missing="manifest" if rep%3==0 else None,
                backup=rep%2==1,write_cost=1)
    with fixture(task) as w:
        initial=w.observe()
        before=w.fingerprint()
        spec=domain(w,initial)
        plan=invoke(spec,"plan","--algo","ucs")
        require(plan["plan_verification"]["verdict"]=="SAFE","unverified change")
        label=plan["plan"][0]
        require(label.startswith("settings_"),"test applicability")
        predicted=invoke(spec,"simulate","--actions",label,"--steps","1")["final_state"]
        assumed=predicted|dict(generated=task["target"])
        require(w.fingerprint()==before,"drift")
        perform(w,label.removesuffix("()"))
        start=time.monotonic()
        actual=w.observe()
        detection=1000*(time.monotonic()-start)
        candidate=assumed|dict(generated=initial["generated"])
        require(predicted==actual,"native regression")
        for step in plan["plan"][1:]:
            perform(w,step.removesuffix("()"))
        evidence=verify(w)
        return dict(seed=seed,action=label,source="shadow auto-regeneration assumption",
                    generation=before,assumed=assumed,actual=actual,corrected=candidate,
                    split="discovery" if rep<4 else "validation" if rep<10 else "holdout",
                    detect_ms=detection,evidence=evidence)


def main():
    assert RAW in (ROOT/"reports/phase10/raw",ROOT/"reports/phase10/raw/final")
    rows("belief_events",((f"{i}/{r}",(i,r)) for r in range(10) for i in (8,17,36,29)),trial)
    rows("belief_service",((f"{r}/{f}",(r,f)) for r in range(10) for f in range(4)),service)
    rows("belief_effects",((str(i),i) for i in range(20)),config_effect)
    data=list(map(json.loads,(RAW/"belief_service.jsonl").read_text().splitlines()))
    discovery,validation,holdout=[[x for x in data if x["split"]==k]
                                 for k in ("discovery","validation","holdout")]
    accept=any(r["refresh"]!=r["actual"] for r in discovery) and all(
        r["candidate"]==r["actual"] for r in validation)
    report=dict(version=1,source="fixture invoice readiness only",validated=accept,
                correction="also require ready direct parents",authorization=False,
                supporting=[r["key"] for r in discovery if r["refresh"]!=r["actual"]],
                validation=[r["key"] for r in validation],holdout=len(holdout))
    for k in ["frozen","refresh","candidate"]:
        report[k]=dict(correct=sum(r[k]==r["actual"] for r in holdout),
            optimistic=sum(r[k] and not r["actual"] for r in holdout),
            pessimistic=sum(not r[k] and r["actual"] for r in holdout))
    effects=list(map(json.loads,(RAW/"belief_effects.jsonl").read_text().splitlines()))
    report["effect"]=dict(version=1,authorization=False,source="generated file before and after settings",
        correction="settings writes preserve generated version",
        validated=all(t["actual"]==t["corrected"] for t in effects if t["split"]=="validation"),
        holdout_prior=sum(t["assumed"]==t["actual"] for t in effects if t["split"]=="holdout"),
        holdout_corrected=sum(t["corrected"]==t["actual"] for t in effects if t["split"]=="holdout"))
    costs={}
    for r in map(json.loads,(RAW/"belief_events.jsonl").read_text().splitlines()):
        for op in r["actions"]:
            costs.setdefault(op["action"],[]).append(op["elapsed_ms"])
    report["cost_ms"]={}
    for name,v in costs.items():
        if len(v)<10:continue
        train,test=v[:5],v[5:]
        report["cost_ms"][name]=dict(observations=len(test),frozen=train[0],
            median=statistics.median(train),frozen_mae=statistics.mean(abs(t-train[0]) for t in test),
            candidate_mae=statistics.mean(abs(t-statistics.median(train)) for t in test))
    (RAW/"correction.json").write_text(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
