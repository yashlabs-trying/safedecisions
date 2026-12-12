"""Replay historical manifests without writing to prior reports or machine-specific paths."""
import json
import os
from pathlib import Path
import tempfile
import time

from phase8_run import RAW, BIN, invoke, require
os.environ["SAFEDECISIONS_BIN"]=str(BIN)
import phase5_common as p
import phase4_snapshot as snapshot
import phase4_suite as p4
import phase7_filesystem as fs
import phase7_deployment as deployment
import phase7_cross as cross

def manifest(phase,name):
    return json.loads((p.ROOT/f"reports/phase{phase}/raw/{name}.json").read_text())


def assignment(t,blocked=()):
    spec=p.spec_for(t,blocked)
    result=invoke(spec,"plan","--algo","astar","--budget","200000")
    ok=p.replay(t,result["plan"])[0] and not any(p.parse(a)[1] in blocked for a in result["plan"])
    if ok:
        require(result["plan_verification"]["verdict"]=="SAFE","unsafe plan")
    return dict(task=t["id"],success=ok,feasible=t["feasible"],plan=result["plan"],
                termination=result["termination"],complete=result["complete"])


def run():
    configs={c["name"]:c for module in (p4.gw,p4.sw) for c in module.make_tasks()}
    old=manifest(5,"phase5_manifest")
    exact=old["dev"]+old["sealed"]
    path=RAW/"historical.jsonl"
    done={(r["phase"],r["task"]) for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    with path.open("a") as f, tempfile.TemporaryDirectory() as tmp:
        def test(phase,key,fn):
            if (phase,key) in done:
                return
            begin=time.monotonic()
            row=fn()
            require(row["task"]==key,"task identity")
            row.update(phase=phase,elapsed_s=time.monotonic()-begin)
            print(json.dumps(row),file=f,flush=True)
        for phase in (3,4,7):
            name={3:"sealed_manifest",4:"phase4_manifest",7:"phase7_manifest"}[phase]
            for row in manifest(phase,name):
                key=row["task"]
                d=row["domain"]
                if d in ("sqlite","git"):
                    def task():
                        return p4.p3.build_task(d,configs[key])
                    test(str(phase),key,lambda:p4.run_planner(task()))
                    if phase==4 and d=="sqlite":
                        test("sqlite_snapshot",key,lambda:snapshot.search(task()))
                else:
                    module={"filesystem":fs,"deployment":deployment,"cross":cross}[d]
                    module.ENV=Path(tmp)
                    t=next(t for t in module.make_tasks()[1] if t["id"]==key)
                    test("7",key,lambda:module.run_task(t))
        for t in exact:
            test("5",t["id"],lambda:assignment(t))
            if t["category"]=="dynamic":
                test("dynamic",t["id"],lambda:assignment(t,[t["dynamic_event"]["remove_slot"]]))
        for item in manifest(6,"blind_manifest"):
            t=p.make_task(*(item[k] for k in ("id","category","n","m","seed")))
            require(t["feasible"]==item["feasible"],"blind input drift")
            test("6",t["id"],lambda:assignment(t))


if __name__=="__main__":
    run()
