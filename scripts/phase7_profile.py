import subprocess, time, json
BIN="/home/yashs/sd-target/release/safedecisions"
spec="reports/phase7/env/assign_500.json"
for name,args in [("compile",[BIN,"compile",spec,"--json"]),("plan",[BIN,"plan",spec,"--algo","astar","--horizon","500","--budget","200000"])]:
    t=time.time(); p=subprocess.run(args,capture_output=True,text=True); dt=time.time()-t
    print(name,round(dt,3),"exit",p.returncode,"stdout",len(p.stdout),"stderr",p.stderr[:100])
    open(f"/tmp/p7_{name}.json","w").write(p.stdout)
