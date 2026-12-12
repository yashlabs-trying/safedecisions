import json,sys,time
sys.path.insert(0,"scripts")
import phase5_common as p, phase5_planner as pp, phase5_cpsat as pc
t=p.make_task("p6scale_500","deploy",500,500,9500)
r=pp.run(t,timeout=60)
print("product",r["success"],r.get("termination"),r["wall_s"])
try:
 c=pc.solve(t); print("cpsat",c["success"],c["status"],c["wall_s"])
except Exception as e: print("cpsat_error",repr(e))
