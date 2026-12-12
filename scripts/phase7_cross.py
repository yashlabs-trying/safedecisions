"""Real cross-system tasks: config file + SQLite database + local process."""
import json
import random
import re
import shutil
import sqlite3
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
SERVICE = "import time\nwhile True:\n time.sleep(0.2)\n"


def make_tasks():
    rng = random.Random(909)
    dev, sealed = [], []
    for i in range(13):
        cv = rng.randint(1, 3)
        dv = rng.randint(1, 3)
        t = {"id": f"p7x_{'d' if i < 3 else 's'}_{i:02d}", "domain": "cross",
             "cfg": cv, "db": dv, "split": "dev" if i < 3 else "sealed",
             "seed": 9000 + i}
        (dev if i < 3 else sealed).append(t)
    return dev, sealed


def make_spec(t):
    def act(name, pre, target, value):
        return {"name": name, "params": [], "pre": pre,
                "effects": [{"target": target, "index": None, "value": value}],
                "unmodeled": False}
    actions = [
        {"name": "set_config", "params": [], "pre": ["!cfg_ready"],
         "effects": [{"target": "cfg", "index": None, "value": str(t["cfg"])},
                     {"target": "cfg_ready", "index": None, "value": "true"}],
         "unmodeled": False},
        {"name": "set_db", "params": [], "pre": ["cfg_ready", "!db_ready"],
         "effects": [{"target": "db", "index": None, "value": str(t["db"])},
                     {"target": "db_ready", "index": None, "value": "true"}],
         "unmodeled": False},
        {"name": "start_service", "params": [], "pre": ["cfg_ready", "db_ready", "!running"],
         "effects": [{"target": "running", "index": None, "value": "true"}],
         "unmodeled": False},
    ]
    return {"name": t["id"], "version": 1, "description": "cross filesystem/db/process",
            "types": {}, "enums": {}, "constants": {},
            "variables": [
                {"name": "cfg", "kind": "state", "type": "int", "default": 0,
                 "min": 0, "max": 3, "init": "0"},
                {"name": "db", "kind": "state", "type": "int", "default": 0,
                 "min": 0, "max": 3, "init": "0"},
                {"name": "cfg_ready", "kind": "state", "type": "bool", "default": False, "init": "false"},
                {"name": "db_ready", "kind": "state", "type": "bool", "default": False, "init": "false"},
                {"name": "running", "kind": "state", "type": "bool", "default": False, "init": "false"},
            ], "actions": actions, "rules": [], "invariants": [], "terminations": [],
            "goal": f"cfg == {t['cfg']} && db == {t['db']} && running",
            "reward": "0.0", "horizon": 3, "discount": 1.0, "max_ground_actions": 16}


def run_task(t):
    tmp = Path(tempfile.mkdtemp(prefix="p7x_"))
    db = tmp / "app.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE state(name TEXT PRIMARY KEY, value INTEGER)")
    conn.execute("INSERT INTO state VALUES ('cfg',0),('db',0)")
    conn.commit()
    conn.close()
    spec = make_spec(t)
    sp = ENV / f"{t['id']}.json"
    sp.write_text(json.dumps(spec, indent=2))
    t0 = time.time()
    pr = ab.cli("plan", sp, "--algo", "astar", "--horizon", "3", "--budget", "10000")
    wall = time.time() - t0
    plan = list(pr.get("plan", [])) if pr and pr.get("found") else []
    proc = None
    for a in plan:
        a = a.rstrip("()")
        if a == "set_config":
            (tmp / "config.txt").write_text(str(t["cfg"]))
        elif a == "set_db":
            c = sqlite3.connect(db)
            c.execute("UPDATE state SET value=? WHERE name='db'", (t["db"],))
            c.commit()
            c.close()
        elif a == "start_service":
            proc = subprocess.Popen([sys.executable, "-c", SERVICE], cwd=str(tmp))
    health = proc is not None and proc.poll() is None
    cfg_ok = (tmp / "config.txt").exists() and (tmp / "config.txt").read_text().strip() == str(t["cfg"])
    c = sqlite3.connect(db)
    dbval = c.execute("SELECT value FROM state WHERE name='db'").fetchone()[0]
    integrity = c.execute("PRAGMA integrity_check").fetchone()[0]
    c.close()
    success = bool(plan and health and cfg_ok and dbval == t["db"] and integrity == "ok")
    if proc:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except Exception:
            proc.kill()
    shutil.rmtree(tmp, ignore_errors=True)
    return {"task": t["id"], "split": t["split"], "success": success,
            "plan": plan, "plan_len": len(plan), "wall_s": wall,
            "health": health, "cfg_ok": cfg_ok, "db_value": dbval,
            "integrity": integrity, "feasible": True}


def main():
    dev, sealed = make_tasks()
    rows = [run_task(t) for t in dev + sealed]
    out = {"domain": "cross", "rows": rows,
           "summary": {"tasks": len(rows), "success": sum(r["success"] for r in rows),
                       "wall_s": sum(r["wall_s"] for r in rows)}}
    (RAW / "cross.json").write_text(json.dumps(out, indent=2))
    (RAW / "cross_manifest.json").write_text(json.dumps(dev + sealed, indent=2))
    print(json.dumps(out["summary"], indent=2))
    for r in rows:
        print(r["task"], r["success"], r["plan_len"], round(r["wall_s"], 3))


if __name__ == "__main__":
    main()
