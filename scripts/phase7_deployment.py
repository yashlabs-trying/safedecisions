"""Real local deployment tasks: actual child processes + health checks."""
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_bench as ab

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
RAW = ROOT / "reports/phase7/raw"
ENV = ROOT / "reports/phase7/env"


def make_tasks():
    rng = random.Random(808)
    dev, sealed = [], []
    for i in range(13):
        n = rng.randint(2, 4)
        services = [f"s{j}" for j in range(n)]
        target = {s: rng.randint(1, 3) for s in services}
        deps = {s: [] for s in services}
        for j in range(1, n):
            if rng.random() < 0.5:
                deps[services[j]].append(services[j - 1])
        t = {"id": f"p7dep_{'d' if i < 3 else 's'}_{i:02d}",
             "domain": "deployment", "services": services, "target": target,
             "deps": deps, "split": "dev" if i < 3 else "sealed", "seed": 8000 + i}
        (dev if i < 3 else sealed).append(t)
    return dev, sealed


def make_spec(t):
    actions = []
    for s in t["services"]:
        for v in range(1, 4):
            pre = [f"!running({s})"] + [f"running({d})" for d in t["deps"][s]]
            actions.append({"name": f"start_{s}_v{v}", "params": [], "pre": pre,
                            "effects": [{"target": "running", "index": s, "value": "true"},
                                        {"target": "version", "index": s, "value": str(v)}],
                            "unmodeled": False})
        # stop only if no running dependent
        pre = [f"running({s})"] + [f"!running({d})" for d in t["services"] if s in t["deps"][d]]
        actions.append({"name": f"stop_{s}", "params": [], "pre": pre,
                        "effects": [{"target": "running", "index": s, "value": "false"}],
                        "unmodeled": False})
    goal = " && ".join(f"running({s}) && version({s}) == {v}" for s, v in t["target"].items())
    return {"name": t["id"], "version": 1, "description": "real local services",
            "types": {"S": t["services"]}, "enums": {}, "constants": {},
            "variables": [
                {"name": "running", "kind": "state", "type": "bool", "entity": "S",
                 "default": False, "init": "false"},
                {"name": "version", "kind": "state", "type": "int", "entity": "S",
                 "default": 0, "min": 0, "max": 3, "init": "0"}],
            "actions": actions, "rules": [], "invariants": [], "terminations": [],
            "goal": goal, "reward": "0.0", "horizon": len(t["services"]) + 2,
            "discount": 1.0, "max_ground_actions": 256}


SERVICE = "import time,sys\nwhile True:\n time.sleep(0.2)\n"


def run_task(t):
    tmp = Path(tempfile.mkdtemp(prefix="p7dep_"))
    spec = make_spec(t)
    sp = ENV / f"{t['id']}.json"
    sp.write_text(json.dumps(spec, indent=2))
    t0 = time.time()
    pr = ab.cli("plan", sp, "--algo", "astar", "--horizon", str(spec["horizon"]), "--budget", "200000")
    wall = time.time() - t0
    plan = list(pr.get("plan", [])) if pr and pr.get("found") else []
    running = {}
    versions = {s: 0 for s in t["services"]}
    ok = True
    for a in plan:
        a = a.rstrip("()")
        m = re.match(r"^start_(s\d+)_v(\d+)$", a)
        if m:
            s, v = m.group(1), int(m.group(2))
            if s in running or any(d not in running for d in t["deps"][s]):
                ok = False
                break
            p = subprocess.Popen([sys.executable, "-c", SERVICE], cwd=str(tmp))
            running[s] = p
            versions[s] = v
            continue
        m = re.match(r"^stop_(s\d+)$", a)
        if m:
            s = m.group(1)
            if s not in running:
                ok = False
                break
            running.pop(s).terminate()
            continue
        ok = False
        break
    # actual health checks
    health = all(p.poll() is None for p in running.values())
    success = bool(ok and health and all(s in running for s in t["services"])
                   and all(versions[s] == v for s, v in t["target"].items()))
    for p in running.values():
        p.terminate()
    for p in running.values():
        try:
            p.wait(timeout=2)
        except Exception:
            p.kill()
    shutil.rmtree(tmp, ignore_errors=True)
    return {"task": t["id"], "split": t["split"], "success": success,
            "plan": plan, "plan_len": len(plan), "wall_s": wall,
            "health": health, "feasible": True}


def main():
    dev, sealed = make_tasks()
    rows = [run_task(t) for t in dev + sealed]
    out = {"domain": "deployment", "rows": rows,
           "summary": {"tasks": len(rows), "success": sum(r["success"] for r in rows),
                       "wall_s": sum(r["wall_s"] for r in rows)}}
    (RAW / "deployment.json").write_text(json.dumps(out, indent=2))
    (RAW / "deployment_manifest.json").write_text(json.dumps(dev + sealed, indent=2))
    print(json.dumps(out["summary"], indent=2))
    for r in rows:
        print(r["task"], r["success"], r["plan_len"], round(r["wall_s"], 3))


if __name__ == "__main__":
    main()
