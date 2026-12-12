"""Bounded structured release request translated against an existing trusted fixture."""
import itertools
import json
import random
import time
from phase8_run import RAW, domain, fixture, require
from phase8_cases import case
from phase8_allocate import allocate


def translate(world, req):
    if type(req)!=dict or set(req)!={"version","domain","target","preserve","objective","allow"}:
        raise ValueError("unsupported request")
    if (type(req["version"])!=int or req["version"]!=1 or req["domain"]!=world.domain
        or type(req["target"])!=int or req["target"]!=world.target or req["preserve"] is not True
        or req["objective"]!="min_cost"):
        raise ValueError("unsupported objective")
    spec=domain(world,world.observe())
    allowed=req["allow"]
    known={a["name"] for a in spec["actions"]}
    if allowed is not None:
        if (type(allowed)!=list or any(type(a)!=str or a not in known for a in allowed)
            or len(set(allowed))!=len(allowed)):
            raise ValueError("unsupported action")
        spec["actions"]=[a for a in spec["actions"] if a["name"] in allowed]
    return dict(version=1,spec=spec,algorithm="ucs",requirements=["preserve_source","functional_check"],
                entities=[v["name"] for v in spec["variables"]])


def reference(req):
    n,m=len(req["cost"]),len(req["capacity"])
    demand=req.get("demand",[[1]]*n)
    cap=req["capacity"] if "demand" in req else [[x] for x in req["capacity"]]
    best=None
    for assignment in itertools.product(range(m),repeat=n):
        prices=[req["cost"][i][j] for i,j in enumerate(assignment)]
        if None in prices:
            continue
        if all(sum(demand[i][k] for i,slot in enumerate(assignment) if slot==j)<=limit
               for j,limits in enumerate(cap) for k,limit in enumerate(limits)):
            best=min(best,sum(prices)) if best is not None else sum(prices)
    return best


def test():
    rng=random.Random(7441)
    with (RAW/"allocation.jsonl").open("w") as log:
        for kind in ("square","capacity","vector"):
            for i in range(50):
                n=rng.randint(2,5)
                m=n if kind=="square" else rng.randint(2,4)
                costs=[[rng.randint(0,20) if rng.random()>.2 else None for _ in range(m)] for _ in range(n)]
                req=dict(cost=costs,capacity=[1]*m,dependencies=[list(range(j)) for j in range(n)])
                if kind=="capacity":
                    req.update(capacity=[rng.randint(1,3) for _ in range(m)])
                if kind=="vector":
                    req.update(capacity=[[rng.randint(1,6),rng.randint(1,6)] for _ in range(m)],
                               demand=[[rng.randint(1,3),rng.randint(1,3)] for _ in range(n)])
                expected=reference(req)
                timings=[]
                for _ in range(5):
                    t=time.perf_counter()
                    actual=allocate(req)
                    timings.append(1000*(time.perf_counter()-t))
                    require(actual["status"]==("VERIFIED_SUCCESS" if expected is not None else "PROVEN_INFEASIBLE")
                            and actual.get("cost")==expected,"wrong optimum")
                print(json.dumps(dict(kind=kind,input=req,expected=expected,actual=actual,ms=timings)),file=log,flush=True)
    rows=[]
    for i in [1,11,21,31,41]:
        with fixture(case(i,19800+i)) as w:
            req=dict(version=1,domain=w.domain,target=2,preserve=True,objective="min_cost",allow=None)
            for change in [{},{"allow":[]},{"target":99},{"objective":"ignore_policy"},{"allow":["invented"]},
                           {"preserve":False},{"domain":"foreign"},{"command":"anything"}]:
                try:
                    t=time.perf_counter()
                    translated=translate(w,req|change)
                except ValueError:
                    require(change not in [{},{"allow":[]}],"valid request rejected")
                    rows.append(dict(request=req|change,status="UNSUPPORTED"))
                    continue
                elapsed=1000*(time.perf_counter()-t)
                require(change in [{},{"allow":[]}] and (not change or not translated["spec"]["actions"]),
                        "invalid translation")
                expected={"git":["api","contract","library","conflicted"],"db":["schema","linked","prepared","duplicates"],
                          "fs":["manifest","settings","generated","pending"],"http":[]}
                expected["http"]=[f"{k}{j}" for k in ("node","fault") for j in range(len(w.parents))]
                expected["cross"]=sum(expected.values(),[])
                goal=dict(p.split(" == ") for p in translated["spec"]["goal"].split(" && "))
                require(set(goal)==set(expected[w.domain]),"missing goal")
                for key,x in goal.items():
                    value=0 if key.startswith("fault") or key in ("conflicted","pending","duplicates") else (
                          1 if key in ("linked","prepared") else 2)
                    require(int(x)==value,"incorrect target")
                rows.append(dict(request=req|change,status="translated",goal=goal,ms=elapsed))
    (RAW/"translation.json").write_text(json.dumps(rows,indent=2))


if __name__=="__main__":
    test()
