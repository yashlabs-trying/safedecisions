import json, sys, time
sys.path.insert(0, "scripts")
import phase4_suite as p4
import sqlite_world as sw

cfgs = [c for c in sw.make_tasks() if c["name"] not in p4.used]
tasks = [p4.p3.build_task("sqlite", c) for c in cfgs]
rows = []
t0 = time.time()
for t in tasks:
    s = time.time()
    r = p4.run_planner(t)
    r["wall_s"] = time.time() - s
    rows.append(r)
wall = time.time() - t0
out = {"condition": "planner_sqlite", "summary": {
    "tasks": len(rows), "solved": sum(r["success"] for r in rows),
    "native_ops": sum(r["native_ops"] for r in rows),
    "wall_s": wall}, "rows": rows}
open("reports/phase4/raw/planner_sqlite.json", "w").write(json.dumps(out, indent=2))
print(json.dumps(out["summary"], indent=2))
for r in rows:
    print(r["task"], r["success"], r["plan_len"], r["native_ops"], round(r["wall_s"], 4))
