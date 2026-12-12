"""Execute 10 real SQLite and 10 real Git tasks from the Phase 4 environments."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase4_suite as p4
import sqlite_world as sw
import git_world as gw

RAW = Path("reports/phase7/raw")
OLD = json.loads(Path("reports/phase4/raw/planner.json").read_text())


def main():
    sql_names = [r["task"] for r in OLD["results"] if r["domain"] == "sqlite"][:10]
    git_names = [r["task"] for r in OLD["results"] if r["domain"] == "git"][:10]
    sql_cfgs = {c["name"]: c for c in sw.make_tasks()}
    git_cfgs = {c["name"]: c for c in gw.make_tasks()}
    tasks = ([p4.p3.build_task("sqlite", sql_cfgs[n]) for n in sql_names] +
             [p4.p3.build_task("git", git_cfgs[n]) for n in git_names])
    rows = []
    for t in tasks:
        t0 = time.time()
        r = p4.run_planner(t)
        r["wall_s"] = time.time() - t0
        rows.append(r)
        print(t["cfg"]["name"], r["success"], r["native_ops"], round(r["wall_s"], 3), flush=True)
    out = {"rows": rows, "summary": {
        "tasks": len(rows), "solved": sum(r["success"] for r in rows),
        "ops": sum(r["native_ops"] for r in rows),
        "wall_s": sum(r["wall_s"] for r in rows)}}
    (RAW / "gitdb.json").write_text(json.dumps(out, indent=2))
    (RAW / "gitdb_manifest.json").write_text(json.dumps(
        [{"task": r["task"], "domain": r["domain"], "success": r["success"]} for r in rows], indent=2))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
