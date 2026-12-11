import json
import os
import shutil
import time
from pathlib import Path

import sqlite_world as sw
import git_world as gw

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
OUT = ROOT / "reports/phase1/raw"


def med(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2]


# SQLite native action cost (single connection, autocommit)
cfg = sw.make_tasks()[0]
conn = sw.make_db(cfg)
state = sw.cli("simulate", sw.SPECDIR / f"{cfg['name']}.json", "--steps", "0")[0]["final_state"]
n = 500
ts = []
for i in range(n):
    t0 = time.perf_counter()
    conn.execute("BEGIN")
    conn.execute("UPDATE emp SET salary=? WHERE id=?", (100 + (i % 2) * 100, 10))
    conn.execute("ROLLBACK")
    ts.append((time.perf_counter() - t0) * 1e6)
sqlite_action_us = med(ts)

# Git native action cost
cfg2 = gw.make_tasks()[0]
tmp, main, topic = gw.make_repo(cfg2)
try:
    ts = []
    for i in range(100):
        t0 = time.perf_counter()
        (topic / "f1").write_text(f"v{1 + i % 3}")
        ts.append((time.perf_counter() - t0) * 1e6)
    git_modify_us = med(ts)
    ts = []
    for i in range(30):
        (topic / "f1").write_text(f"v{1 + i % 3}")
        t0 = time.perf_counter()
        gw.sh(topic, "add", "-A")
        gw.sh(topic, "commit", "-m", f"c{i}")
        ts.append((time.perf_counter() - t0) * 1e6)
    git_commit_us = med(ts)
    ts = []
    for i in range(10):
        # create a divergent commit on each side for merge cost
        (main / "f2").write_text(f"v{4 + i}")
        gw.sh(main, "add", "-A")
        gw.sh(main, "commit", "-m", "m")
        ts.append(0)
    t0 = time.perf_counter()
    gw.sh(main, "merge", "topic", "--no-edit", check=False)
    git_merge_us = (time.perf_counter() - t0) * 1e6
finally:
    shutil.rmtree(tmp, ignore_errors=True)

out = {
    "sqlite_native_action_us": sqlite_action_us,
    "git_native_modify_us": git_modify_us,
    "git_native_commit_us": git_commit_us,
    "git_native_merge_us": git_merge_us,
    "model_us_per_step_sqlite": 17.61,
    "model_us_per_step_git": 0.550,
    "model_compile_ms_sqlite": 1.872,
    "model_compile_ms_git": 0.357,
}
(OUT / "cost_native.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
