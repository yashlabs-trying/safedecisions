"""Historical Phase 3/4 deterministic regression after Phase 6 changes."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase4_suite as p4
import sqlite_world as sw
import git_world as gw

RAW6 = Path("reports/phase6/raw")


def main():
    sql = [c for c in sw.make_tasks() if c["name"] not in p4.used]
    git = [c for c in gw.make_tasks() if c["name"] not in p4.used]
    tasks = [p4.p3.build_task("sqlite", c) for c in sql] + [p4.p3.build_task("git", c) for c in git]
    t0 = time.time()
    rows = []
    for t in tasks:
        s = time.time()
        r = p4.run_planner(t)
        r["wall_s"] = time.time() - s
        rows.append(r)
    out = {"condition": "phase6_historical_phase4", "summary": {
        "tasks": len(rows), "solved": sum(r["success"] for r in rows),
        "ops": sum(r["native_ops"] for r in rows), "wall_s": time.time() - t0},
        "rows": rows}
    (RAW6 / "historical_phase4.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))
    for r in rows:
        print(r["task"], r["success"], r["native_ops"])


if __name__ == "__main__":
    main()
