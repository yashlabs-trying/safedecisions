"""Compare against independent uniform-cost search on small Boolean systems."""
import heapq
import json
from pathlib import Path
import subprocess
import tempfile
import time
import sys

def problem(noise, impossible):
    names = [f"x{i}" for i in range(noise+5)]
    ops = [(i,[],1) for i in range(noise)]
    ops += [(noise,[],1),(noise+1,[],1),(noise+2,[noise,noise+1],2),
            (noise+2,[],8),(noise+3,[noise+2],1)]
    goal=noise+3+impossible
    actions=[dict(name=f"a{i}",pre=[names[j] for j in pre]+["!"+names[k]],
                  effects=[dict(target=names[k],value="true")],cost=c)
             for i,(k,pre,c) in enumerate(ops)]
    d=dict(name="relevance",variables=[dict(name=s,type="bool") for s in names],
           actions=actions,goal=names[goal],horizon=len(names))
    return d,ops,goal

def oracle(ops,goal):
    pending=[(0,0)]
    seen=set()
    while pending:
        cost,state=heapq.heappop(pending)
        if state in seen:continue
        seen.add(state)
        if state>>goal&1:return cost
        for k,pre,c in ops:
            if not state>>k&1 and all(state>>j&1 for j in pre):
                heapq.heappush(pending,(cost+c,state|1<<k))

def main(binaries):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"input"
        for count in [0,5,10]:
            for impossible in [False,True]:
                domain,ops,goal=problem(count,impossible)
                expected=oracle(ops,goal)
                path.write_text(json.dumps(domain))
                for rep in range(5):
                    for binary in binaries[::1 if rep%2==0 else -1]:
                        start=time.perf_counter()
                        a=json.loads(subprocess.check_output([binary,"plan",path,"--algo","ucs"],timeout=30))
                        elapsed=1000*(time.perf_counter()-start)
                        cost=sum(ops[i][2] for i in a["action_ids"]) if a["found"] else None
                        assert a["complete"] and cost==expected and not a["step_errors"]
                        if a["found"]:
                            assert a["plan_verification"]["verdict"]=="SAFE"
                        print(json.dumps(dict(noise=count,impossible=impossible,rep=rep,binary=Path(binary).name,
                              wall_ms=elapsed,plan=a["plan"],cost=cost,oracle=expected,
                              checks=a["expanded"]*a.get("candidate_actions",len(ops)),
                              expanded=a["expanded"],generated=a["generated"])),flush=True)

if __name__=="__main__":
    main(sys.argv[1:])
