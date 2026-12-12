"""External benchmark. FD_ROOT must point to the pinned release build."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import ortools
from ortools.sat.python import cp_model
import phase5_common as p
from phase8_allocate import allocate
from phase8_run import RAW, domain, fixture, invoke, perform, require, verify
from phase8_cases import case

FD=Path(os.getenv("FD_ROOT","upstream/downward")).resolve()


def downward(spec):
    """Encode each finite equality as a fact. Assignment deletes all other values."""
    def atom(key,v):
        return f"({key}-v{v})".replace("v-","vm")
    values={v["name"]:{str(v["default"])} for v in spec["variables"]}
    for a in spec["actions"]:
        for e in a["effects"]:
            values[e["target"]].add(e["value"])
        for cond in a["pre"]:
            k,x=cond.split(" == ")
            values[k].add(x)
    for cond in spec["goal"].split(" && "):
        k,x=cond.split(" == ")
        values[k].add(x)
    predicates=" ".join(atom(k,v) for k,vs in values.items() for v in sorted(vs))
    d=["(define (domain engineering) (:requirements :strips :action-costs)",
       f"(:predicates {predicates}) (:functions (total-cost))"]
    for idx,a in enumerate(spec["actions"]):
        pre=" ".join(atom(*s.split(" == ")) for s in a["pre"])
        effects=[]
        for e in a["effects"]:
            k,x=e["target"],e["value"]
            effects.append(atom(k,x))
            effects.extend(f"(not {atom(k,v)})" for v in sorted(values[k]-{x}))
        d.append(f"(:action a{idx} :parameters () :precondition (and {pre}) "
                 f":effect (and {' '.join(effects)} (increase (total-cost) {a['cost']})))")
    init=" ".join(atom(v["name"],str(v["default"])) for v in spec["variables"])
    goal=" ".join(atom(*s.split(" == ")) for s in spec["goal"].split(" && "))
    q=(f"(define (problem release) (:domain engineering) (:init (= (total-cost) 0) {init}) "
       f"(:goal (and {goal})) (:metric minimize (total-cost)))")
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp)/"d.pddl").write_text("\n".join(d+[')']))
        (Path(tmp)/"p.pddl").write_text(q)
        run=subprocess.run([sys.executable,FD/"fast-downward.py","--build","release","d.pddl",
                            "p.pddl","--search","astar(lmcut())"],capture_output=True,cwd=tmp,
                           text=True,timeout=10)
        require(run.returncode==0,(run.stdout+run.stderr)[-800:])
        labels=[spec["actions"][int(line[2:-1])]["name"]+"()" for line in
                (Path(tmp)/"sas_plan").read_text().splitlines() if line.startswith("(a")]
        return labels,[s for s in run.stdout.splitlines() if "time" in s.lower()][-12:]


def sequential(i,rep,solver):
    t=case(i,80600+rep*100+i)
    with fixture(t) as w:
        stamp=w.fingerprint()
        start=time.perf_counter()
        spec=domain(w,w.observe())
        if solver=="fd":
            plan,detail=downward(spec)
        else:
            r=invoke(spec,"plan","--algo","ucs","--budget","15000")
            plan,detail=r["plan"],r["timings"]
        elapsed=1000*(time.perf_counter()-start)
        require(invoke(spec,"checkplan","--actions",";".join(plan))["verdict"]=="SAFE","invalid plan")
        costs={a["name"]+"()":a["cost"] for a in spec["actions"]}
        for label in plan:
            require(stamp==w.fingerprint(),"state drift")
            perform(w,label.removesuffix("()"))
            stamp=w.fingerprint()
        evidence=verify(w)
        return dict(domain=t["domain"],solver=solver,plan=plan,detail=detail,planning_ms=elapsed,
                    wall_ms=1000*(time.perf_counter()-start),cost=sum(costs[a] for a in plan),evidence=evidence)


def matching(t,solver):
    start=time.perf_counter()
    if solver=="rust":
        ans=invoke(p.spec_for(t),"plan","--algo","astar","--budget","200000")
        plan=ans["plan"]
        status=ans["termination"]
        internal=ans["elapsed_ms"]
    else:
        req=dict(cost=[[0 if j in p._allowed(t,i) else None for j in range(t["m"])] for i in range(t["n"])],
                 capacity=[1]*t["m"],dependencies=[p._deps(t,i) for i in range(t["n"])])
        begin=time.perf_counter()
        ans=allocate(req)
        internal=1000*(time.perf_counter()-begin)
        plan=[f"assign_w{i}_s{ans['assignment'][i]}" for i in ans.get("order",[])]
        status=ans["status"]
    success=p.replay(t,plan)[0]
    require(success==t["feasible"] and (success or status in ("infeasible","PROVEN_INFEASIBLE")),"assignment")
    return dict(solver=solver,success=success,plan=plan,status=status,algorithm=ans["algorithm"],
                internal_ms=internal,wall_ms=1000*(time.perf_counter()-start))


def scheduling(rep):
    # Two workers, unit jobs, two strict barriers. Packing lower bound is attainable.
    levels=[3+rep,4,5+rep]
    start=time.perf_counter()
    model=cp_model.CpModel()
    end=model.new_int_var(0,30,"finish")
    prev=[]
    jobs=[]
    for n in levels:
        row=[model.new_int_var(0,29,"") for _ in range(n)]
        for j in row:
            for k in prev:
                model.add(j>=k+1)
            model.add(end>=j+1)
        prev=row
        jobs+=row
    model.add_cumulative([model.new_fixed_size_interval_var(j,1,"") for j in jobs],[1]*len(jobs),2)
    model.minimize(end)
    solver=cp_model.CpSolver()
    solver.parameters.num_workers=1
    solver.parameters.max_time_in_seconds=5
    status=solver.solve(model)
    result=dict(levels=levels,status=solver.status_name(status),ms=1000*(time.perf_counter()-start))
    if status in (cp_model.FEASIBLE,cp_model.OPTIMAL):
        starts=[solver.value(j) for j in jobs]
        finish=solver.value(end)
        require(all(starts.count(v)<=2 for v in starts) and max(starts)<finish,"capacity")
        for k in [levels[0],sum(levels[:2])]:
            require(max(starts[:k])<min(starts[k:]),"precedence")
        result.update(starts=starts,finish=finish,lower_bound=sum((n+1)//2 for n in levels))
    return result


def main():
    commit=subprocess.check_output(["git","-C",FD,"rev-parse","HEAD"],text=True).strip()
    require(commit=="00e36209479b0159b3880ac9d73a19fcd57883e5" and ortools.__version__=="9.15.6755","version")
    path=RAW/"industry.jsonl"
    done={r["key"] for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    manifest=json.loads((p.RAW/"phase5_manifest.json").read_text())
    with path.open("a") as log:
        def record(key,fn):
            if key in done:
                return
            row=fn()
            print(json.dumps(dict(key=key,fd=commit,ortools=ortools.__version__,**row)),file=log,flush=True)
        for rep in range(5):
            for i in [1,17,23,40,49]:
                for solver in (["fd","rust"] if rep%2 else ["rust","fd"]):
                    record(f"release/{i}/{rep}/{solver}",lambda:sequential(i,rep,solver))
            for t in manifest["dev"]+manifest["sealed"]:
                for solver in (["rust","or"] if rep%2 else ["or","rust"]):
                    record(f"assign/{t['id']}/{rep}/{solver}",lambda:matching(t,solver))
            record(f"schedule/{rep}",lambda:scheduling(rep))
            print(rep,flush=True)


if __name__=="__main__":
    main()
