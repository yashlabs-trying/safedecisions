import json, sys, time
sys.path.insert(0, "scripts")
import phase5_common as p
import phase5_cpsat as pc

rows=[]
for n in (500, 1000):
    t=p.make_task(f"scale_{n}","deploy",n,n,9000+n)
    t0=time.time()
    try:
        r=pc.solve(t)
        rows.append({"n":n,"cpsat_success":r["success"],"status":r["status"],
                     "wall":r["wall_s"],"plan_len":r["plan_len"]})
    except Exception as e:
        rows.append({"n":n,"error":repr(e),"wall":time.time()-t0})
    print(rows[-1],flush=True)
open("reports/phase5/raw/scaling_big.json","w").write(json.dumps(rows,indent=2))
