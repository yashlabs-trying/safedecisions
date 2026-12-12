import json
from pathlib import Path

root=Path("/mnt/c/Users/yashs/safedecisions")
raw=root/"reports/phase7/raw"
def load(n): return json.loads((raw/n).read_text())
fs=load("filesystem.json"); dep=load("deployment.json"); cross=load("cross.json"); gd=load("gitdb.json")
rows=[]
for r in fs["rows"]:
    if r["split"]=="sealed": rows.append({"task":r["task"],"domain":"filesystem","executed":True,"feasible":True,"solved":r["success"],"source":"new"})
for r in dep["rows"]:
    if r["split"]=="sealed": rows.append({"task":r["task"],"domain":"deployment","executed":True,"feasible":True,"solved":r["success"],"source":"new"})
for r in cross["rows"]:
    if r["split"]=="sealed": rows.append({"task":r["task"],"domain":"cross","executed":True,"feasible":True,"solved":r["success"],"source":"new"})
# gitdb rows are already 10 sqlite + 10 git
for r in gd["rows"]:
    rows.append({"task":r["task"],"domain":r["domain"],"executed":True,"feasible":bool(r["success"] or r["plan_len"]),"solved":r["success"],"source":"phase4-real"})
# 10 sqlite + 10 git + 10 fs + 10 dep + 10 cross = 50
rows=[r for r in rows if r["domain"] in ("sqlite","git")][:] + [r for r in rows if r["domain"] not in ("sqlite","git")]
# keep 50 exactly: 10 sqlite,10 git,10 fs,10 dep,10 cross
out=[]
for d in ("sqlite","git","filesystem","deployment","cross"):
    out += [r for r in rows if r["domain"]==d][:10]
open(raw/"phase7_manifest.json","w").write(json.dumps(out,indent=2))
print(len(out))
from collections import Counter
print(Counter((r["domain"],r["solved"]) for r in out))
