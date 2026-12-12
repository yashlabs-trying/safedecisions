import json, subprocess, os, sys
from pathlib import Path
root=Path("/mnt/c/Users/yashs/safedecisions")
old=json.load(open(root/"reports/phase5/raw/planner.json"))
new=json.load(open(root/"reports/phase6/raw/planner_new.json"))
def stats(rows):
    return {"tasks":len(rows),"expanded":sum(r.get("expanded") or 0 for r in rows),
            "generated":sum(r.get("generated") or 0 for r in rows),
            "unique":sum(r.get("unique_states") or 0 for r in rows),
            "timeouts":sum(1 for r in rows if r.get("timed_out"))}
prof={"old":stats(old["rows"]),"new":stats(new["rows"]),
      "old_success":old["summary"]["success"],"new_success":new["summary"]["success"]}
src=subprocess.run(["git","ls-files","src/*.rs"],cwd=root,capture_output=True,text=True).stdout.split()
lines={}
for f in src:
    lines[f]=len(open(root/f,encoding="utf-8").read().splitlines())
prof["source_lines"]=lines
prof["source_total"]=sum(lines.values())
prof["assign_lines"]=lines.get("src/assign.rs")
prof["binary_bytes"]=os.path.getsize("/home/yashs/sd-target/release/safedecisions")
open(root/"reports/phase6/raw/profile.json","w").write(json.dumps(prof,indent=2))
print(json.dumps(prof,indent=2))
