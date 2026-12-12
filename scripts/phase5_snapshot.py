"""Independent real-state snapshot/BFS search for the Phase 5 assignment model."""
import json
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p

RAW = p.RAW
BUDGET = 30


def clone(st):
    return {"assigned": dict(st["assigned"]), "used": set(st["used"])}


def run(task, blocked=()):
    blocked = set(blocked)
    root = p.initial_state(task)
    q = deque([(root, [])])
    expanded = 0
    ops = 0
    while q and expanded < BUDGET:
        st, plan = q.popleft()
        expanded += 1
        if p.goal(task, st):
            return {"task": task["id"], "success": True, "plan": plan, "nodes": expanded,
                    "native_ops": ops}
        for w in range(task["n"]):
            if w in st["assigned"]:
                continue
            if any(q not in st["assigned"] for q in p._deps(task, w)):
                continue
            for s in p._allowed(task, w):
                if s in blocked or s in st["used"]:
                    continue
                child = clone(st)
                ok, _ = p.apply(child, f"assign_w{w}_s{s}()", task)
                ops += 1
                if ok:
                    q.append((child, plan + [f"assign_w{w}_s{s}()"]))
    return {"task": task["id"], "success": False, "plan": [], "nodes": expanded,
            "native_ops": ops, "complete": not q}


def main():
    man = json.loads((RAW / "phase5_manifest.json").read_text())
    tasks = man["dev"] + man["sealed"]
    rows = [run(t) for t in tasks]
    out = {"condition": "phase5_snapshot", "node_budget": BUDGET, "rows": rows,
           "summary": {"tasks": len(rows),
                       "success": sum(r["success"] for r in rows),
                       "feasible": sum(1 for t in tasks if t["feasible"]),
                       "ops": sum(r["native_ops"] for r in rows),
                       "nodes": sum(r["nodes"] for r in rows)}}
    (RAW / "snapshot.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))
    for r in rows:
        print(r["task"], r["success"], r["nodes"], r["native_ops"])


if __name__ == "__main__":
    main()
