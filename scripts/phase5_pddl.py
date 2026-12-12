"""PDDL/Fast Downward comparison for the Phase 5 shared assignment model."""
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p

ROOT = p.ROOT
FD = ROOT / "upstream/downward/fast-downward.py"
RAW = p.RAW


def domain(task):
    lines = ["(define (domain p5assign)", "(:requirements :strips)",
             "(:predicates (assigned ?w) (used ?s))",
             "(:constants " + " ".join(task["workloads"] + task["slots"]) + ")"]
    for w in range(task["n"]):
        for s in p._allowed(task, w):
            pre = [f"(not (assigned w{w}))", f"(not (used s{s}))"]
            pre += [f"(assigned w{q})" for q in p._deps(task, w)]
            lines.append(f"(:action assign_w{w}_s{s} :parameters () "
                         f":precondition (and {' '.join(pre)}) "
                         f":effect (and (assigned w{w}) (used s{s})))")
    lines.append(")")
    return "\n".join(lines)


def problem(task):
    goal = " ".join(f"(assigned w{w})" for w in range(task["n"]))
    return ("(define (problem p) (:domain p5assign)\n"
            "(:init)\n"
            f"(:goal (and {goal}))\n)")


def parse_plan(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("["):
            continue
        parts = line.split()
        if parts and parts[-1].startswith("("):
            parts = parts[:-1]
        if not parts:
            continue
        name = parts[0]
        if name.startswith("assign_w"):
            out.append(name + "()")
    return out


def run(task):
    d = domain(task)
    q = problem(task)
    tmp = Path(tempfile.mkdtemp(prefix="p5fd_"))
    dp, pp = tmp / "domain.pddl", tmp / "problem.pddl"
    dp.write_text(d)
    pp.write_text(q)
    t0 = time.time()
    try:
        proc = subprocess.run(["python3", str(FD), "--build", "release",
                               "--alias", "lama-first", str(dp), str(pp)],
                              capture_output=True, text=True, timeout=20)
        out = proc.stdout + proc.stderr
        plan = parse_plan(out)
        ok, err, st = p.replay(task, plan) if plan else (False, "no plan", p.initial_state(task))
        res = {"task": task["id"], "category": task["category"], "feasible": task["feasible"],
               "success": bool(ok), "plan": plan, "plan_len": len(plan),
               "native_ops": len(plan), "replay_error": err,
               "fd_solution": "Solution found" in out,
               "fd_exit": proc.returncode, "wall_s": time.time() - t0}
    except subprocess.TimeoutExpired:
        res = {"task": task["id"], "category": task["category"], "feasible": task["feasible"],
               "success": False, "plan": [], "plan_len": 0, "native_ops": 0,
               "timeout": True, "wall_s": time.time() - t0}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return res


def main():
    man = json.loads((RAW / "phase5_manifest.json").read_text())
    tasks = man["dev"] + man["sealed"]
    rows = [run(t) for t in tasks]
    out = {"condition": "phase5_fast_downward", "alias": "lama-first", "rows": rows,
           "summary": {"tasks": len(rows),
                       "success": sum(r["success"] for r in rows),
                       "feasible": sum(r["feasible"] for r in rows),
                       "ops": sum(r["native_ops"] for r in rows),
                       "wall_s": sum(r["wall_s"] for r in rows),
                       "timeouts": sum(1 for r in rows if r.get("timeout"))}}
    (RAW / "fast_downward.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))
    for r in rows:
        print(r["task"], r["success"], len(r["plan"]), round(r["wall_s"], 3))


if __name__ == "__main__":
    main()
