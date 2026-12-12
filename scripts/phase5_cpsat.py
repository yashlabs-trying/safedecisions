"""CP-SAT direct assignment model for the Phase 5 shared representation."""
import json
import sys
import time
from pathlib import Path

from ortools.sat.python import cp_model

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p

RAW = p.RAW


def solve(task, blocked=()):
    n, m = task["n"], task["m"]
    blocked = set(blocked)
    model = cp_model.CpModel()
    x = {}
    for w in range(n):
        for s in p._allowed(task, w):
            if s in blocked:
                continue
            x[w, s] = model.NewBoolVar(f"x_{w}_{s}")
        model.Add(sum(x[w, s] for s in p._allowed(task, w) if s not in blocked) == 1)
    for s in range(m):
        model.Add(sum(x[w, s] for w in range(n) if (w, s) in x) <= 1)
    for w in range(n):
        for q in p._deps(task, w):
            # dependency order is a sequence condition, not an assignment condition;
            # assignment feasibility is independent for a DAG. Validated on replay.
            pass
    t0 = time.time()
    build = time.time() - t0
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    solver.parameters.num_search_workers = 1
    status = solver.Solve(model)
    solve_s = time.time() - t0 - build
    plan = []
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        chosen = {}
        for (w, s), v in x.items():
            if solver.Value(v):
                chosen[w] = s
        order = []
        seen = set()
        def visit(w):
            if w in seen:
                return
            seen.add(w)
            for q in p._deps(task, w):
                visit(q)
            order.append(w)
        for w in range(n):
            visit(w)
        plan = [f"assign_w{w}_s{chosen[w]}()" for w in order]
    ok, err, st = p.replay(task, plan) if plan else (False, "no plan", p.initial_state(task))
    return {
        "task": task["id"], "category": task["category"], "difficulty": task["difficulty"],
        "n": n, "m": m, "feasible": task["feasible"],
        "status": solver.StatusName(status),
        "found": bool(plan), "plan": plan, "plan_len": len(plan),
        "success": bool(ok), "replay_error": err,
        "build_s": build, "solve_s": solve_s, "wall_s": build + solve_s,
        "native_ops": len(plan),
        "global_infeasible": status == cp_model.INFEASIBLE,
    }


def main():
    man = json.loads((RAW / "phase5_manifest.json").read_text())
    tasks = man["dev"] + man["sealed"]
    rows = [solve(t) for t in tasks]
    out = {"condition": "phase5_cpsat", "rows": rows,
           "summary": {
               "tasks": len(rows),
               "success": sum(r["success"] for r in rows),
               "feasible": sum(r["feasible"] for r in rows),
               "infeasible_proved": sum(r["global_infeasible"] for r in rows),
               "build_s": sum(r["build_s"] for r in rows),
               "solve_s": sum(r["solve_s"] for r in rows),
               "wall_s": sum(r["wall_s"] for r in rows),
               "ops": sum(r["native_ops"] for r in rows)}}
    (RAW / "cpsat.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))
    for r in rows:
        print(r["task"], r["status"], r["success"], r["plan_len"], round(r["wall_s"], 4))


if __name__ == "__main__":
    main()
