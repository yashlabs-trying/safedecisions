"""Real filesystem/config engineering tasks with actual file verification."""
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
import phase5_common as p

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
RAW = ROOT / "reports/phase7/raw"
ENV = ROOT / "reports/phase7/env"
BIN = ab.BIN


def make_tasks():
    rng = random.Random(707)
    dev, sealed = [], []
    for i in range(13):
        nfiles = rng.randint(3, 5)
        files = [f"f{j}" for j in range(nfiles)]
        target = {f: rng.randint(1, 3) for f in files}
        init = {f: 0 for f in files}
        deps = {f: [] for f in files}
        for j in range(nfiles):
            if j > 0 and rng.random() < 0.5:
                deps[files[j]].append(files[j - 1])
        t = {"id": f"p7fs_{'d' if i < 3 else 's'}_{i:02d}",
             "domain": "filesystem", "files": files, "target": target,
             "init": init, "deps": deps,
             "seed": 7000 + i, "split": "dev" if i < 3 else "sealed"}
        (dev if i < 3 else sealed).append(t)
    return dev, sealed


def make_spec(t):
    actions = []
    for f in t["files"]:
        for v in range(1, 4):
            pre = [f"!ready({f})"]
            pre += [f"ready({d})" for d in t["deps"][f]]
            actions.append({
                "name": f"write_{f}_v{v}", "params": [],
                "pre": pre,
                "effects": [
                    {"target": "version", "index": f, "value": str(v)},
                    {"target": "ready", "index": f, "value": "true"},
                ],
                "unmodeled": False,
            })
    vars = [
        {"name": "version", "kind": "state", "type": "int", "entity": "File",
         "default": 0, "min": 0, "max": 3, "init": "0"},
        {"name": "ready", "kind": "state", "type": "bool", "entity": "File",
         "default": False, "init": "false"},
    ]
    goal = " && ".join(f"version({f}) == {v}" for f, v in t["target"].items())
    return {"name": t["id"], "version": 1, "description": "real filesystem config",
            "types": {"File": t["files"]}, "enums": {}, "constants": {},
            "variables": vars, "actions": actions, "rules": [],
            "invariants": [], "terminations": [], "goal": goal, "reward": "0.0",
            "horizon": len(t["files"]) + 2, "discount": 1.0, "max_ground_actions": 256}


def apply_files(t, state, label):
    label = label.rstrip("()")
    m = re.match(r"^write_(f\d+)_v(\d+)$", label)
    if not m:
        return False, "bad label"
    f, v = m.group(1), int(m.group(2))
    if state["ready"].get(f):
        return False, "already written"
    for d in t["deps"][f]:
        if not state["ready"].get(d):
            return False, "dependency"
    state["version"][f] = v
    state["ready"][f] = True
    return True, None


def run_task(t):
    tmp = Path(tempfile.mkdtemp(prefix="p7fs_"))
    spec = make_spec(t)
    sp = ENV / f"{t['id']}.json"
    sp.write_text(json.dumps(spec, indent=2))
    t0 = time.time()
    pr = ab.cli("plan", sp, "--algo", "astar", "--horizon", str(spec["horizon"]),
                "--budget", "200000")
    wall = time.time() - t0
    plan = list(pr.get("plan", [])) if pr and pr.get("found") else []
    state = {"version": dict(t["init"]), "ready": {f: False for f in t["files"]}}
    ok = True
    for a in plan:
        good, _ = apply_files(t, state, a)
        if not good:
            ok = False
            break
        # actual file write
        (tmp / f"{a.split('_')[1]}.txt").write_text(str(state["version"][a.split('_')[1]]))
    # independent actual-file verification
    verified = True
    for f, v in t["target"].items():
        path = tmp / f"{f}.txt"
        if not path.exists() or path.read_text().strip() != str(v):
            verified = False
    success = bool(ok and verified and all(state["ready"].get(f) for f in t["files"]))
    shutil.rmtree(tmp, ignore_errors=True)
    return {"task": t["id"], "split": t["split"], "success": success,
            "plan": plan, "plan_len": len(plan), "wall_s": wall,
            "verified_files": verified, "feasible": True}


def main():
    dev, sealed = make_tasks()
    rows = [run_task(t) for t in dev + sealed]
    out = {"domain": "filesystem", "rows": rows,
           "summary": {"tasks": len(rows), "success": sum(r["success"] for r in rows),
                       "wall_s": sum(r["wall_s"] for r in rows)}}
    (RAW / "filesystem.json").write_text(json.dumps(out, indent=2))
    (RAW / "filesystem_manifest.json").write_text(json.dumps(dev + sealed, indent=2))
    print(json.dumps(out["summary"], indent=2))
    for r in rows:
        print(r["task"], r["success"], r["plan_len"], round(r["wall_s"], 3))


if __name__ == "__main__":
    main()
