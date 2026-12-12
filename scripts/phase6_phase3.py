import json, sys, time
sys.path.insert(0, "scripts")
import phase3_suite as p3
import agent_bench as ab

t0=time.time(); tasks=p3.select(); rows=[]
for t in tasks:
    env=ab.make_env(t); verdict=None
    if t["plan"]:
        v=ab.cli("checkplan",t["spec"],"--actions",";".join(t["plan"]))
        verdict=v["verdict"] if v else "ERROR"
        if verdict=="SAFE":
            for a in t["plan"]:
                ok,_=env.apply(a)
                if not ok: break
    rows.append({"task":t["cfg"]["name"],"success":env.goal(),"verdict":verdict,
                 "ops":env.native_ops,"plan_len":len(t["plan"])})
    env.close()
out={"tasks":len(rows),"solved":sum(r["success"] for r in rows),"ops":sum(r["ops"] for r in rows),
     "wall":time.time()-t0,"rows":rows}
open("reports/phase6/raw/historical_phase3.json","w").write(json.dumps(out,indent=2))
print(json.dumps({k:v for k,v in out.items() if k!="rows"},indent=2))
