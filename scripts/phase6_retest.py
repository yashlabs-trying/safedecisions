"""Exact Phase 5 retest with the optimized native product."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p
import phase5_planner as pp

RAW6 = p.ROOT / "reports/phase6/raw"
OLD = p.RAW / "planner.json"


def main():
    man = json.loads((p.RAW / "phase5_manifest.json").read_text())
    tasks = man["dev"] + man["sealed"]
    rows = []
    for t in tasks:
        r = pp.run(t)
        rows.append(r)
        print(t["id"], r["success"], r.get("termination"), round(r["wall_s"], 4), flush=True)
    old = json.loads(OLD.read_text())["rows"]
    oldmap = {r["task"]: r for r in old}
    wins = sum(1 for r in rows if r["success"] and not oldmap.get(r["task"], {}).get("success"))
    losses = sum(1 for r in rows if not r["success"] and oldmap.get(r["task"], {}).get("success"))
    out = {"condition": "phase6_native_optimized", "rows": rows,
           "paired": {"new_wins": wins, "new_losses": losses,
                      "old_feasible_success": sum(1 for r in old if r.get("feasible") and r.get("success")),
                      "new_feasible_success": sum(1 for r in rows if r["feasible"] and r["success"])},
           "summary": {"tasks": len(rows),
                       "success": sum(r["success"] for r in rows),
                       "feasible": sum(r["feasible"] for r in rows),
                       "proved_infeasible": sum(1 for r in rows if r.get("termination") == "infeasible"),
                       "timeouts": sum(1 for r in rows if r.get("timed_out")),
                       "wall_s": sum(r["wall_s"] for r in rows),
                       "ops": sum(r["native_ops"] for r in rows)}}
    (RAW6 / "planner_new.json").write_text(json.dumps(out, indent=2))
    (RAW6 / "planner_old.json").write_text(OLD.read_text())
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
