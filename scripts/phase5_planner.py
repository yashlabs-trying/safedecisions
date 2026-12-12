"""Run the product planner on the Phase 5 assignment suite with a hard timeout."""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_bench as ab
import phase5_common as p

BIN = getattr(ab, "BIN", "/home/yashs/sd-target/release/safedecisions")
RAW = p.RAW
TIMEOUT = 10


def run(task, algo="astar", timeout=TIMEOUT, blocked=()):
    spec = p.spec_for(task, blocked)
    sp = p.SPECS / f"{task['id']}.json"
    sp.write_text(json.dumps(spec, indent=2))
    t0 = time.time()
    try:
        proc = subprocess.run([BIN, "plan", str(sp), "--algo", algo,
                               "--horizon", str(task["n"]), "--budget", "200000"],
                              capture_output=True, text=True, timeout=timeout)
        out = json.loads(proc.stdout) if proc.returncode == 0 and proc.stdout.strip() else {}
        timed_out = False
    except subprocess.TimeoutExpired:
        out = {}
        timed_out = True
    wall = time.time() - t0
    plan = list(out.get("plan", [])) if out.get("found") else []
    ok, err, st = p.replay(task, plan) if plan else (False, "no plan", p.initial_state(task))
    return {
        "task": task["id"], "category": task["category"], "difficulty": task["difficulty"],
        "n": task["n"], "m": task["m"], "feasible": task["feasible"],
        "algo": algo, "timeout_s": timeout, "timed_out": timed_out,
        "found": bool(plan), "plan": plan, "plan_len": len(plan),
        "success": bool(ok), "replay_error": err,
        "termination": out.get("termination"), "complete": out.get("complete"),
        "expanded": out.get("expanded"), "generated": out.get("generated"),
        "unique_states": out.get("unique_states"),
        "wall_s": wall, "native_ops": len(plan),
    }


def main():
    man = json.loads((RAW / "phase5_manifest.json").read_text())
    tasks = man["dev"] + man["sealed"]
    if len(sys.argv) > 1 and sys.argv[1] == "dev":
        tasks = man["dev"]
    rows = []
    for t in tasks:
        r = run(t)
        rows.append(r)
        print(f"{r['task']} success={r['success']} found={r['found']} "
              f"len={r['plan_len']} timeout={r['timed_out']} "
              f"term={r['termination']} wall={r['wall_s']:.2f}", flush=True)
    out = {"condition": "phase5_product_planner", "algorithm": "astar",
           "timeout_s": TIMEOUT, "rows": rows,
           "summary": {"tasks": len(rows),
                       "success": sum(r["success"] for r in rows),
                       "feasible": sum(r["feasible"] for r in rows),
                       "timeouts": sum(r["timed_out"] for r in rows),
                       "ops": sum(r["native_ops"] for r in rows),
                       "wall_s": sum(r["wall_s"] for r in rows)}}
    (RAW / "planner.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
