"""Independent replay audit of Phase 4 planner results using raw SQL/Git checks."""
import json
import subprocess
from pathlib import Path

import agent_bench as ab
import sqlite_world as sw
import git_world as gw
import phase4_suite as p4

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
OUT = ROOT / "reports/phase4/raw"


def raw_sql_goal(cfg, conn):
    k = cfg["goal_kind"]
    one = lambda q, p=(): conn.execute(q, p).fetchone()
    if k in ("insert_dept", "trigger"):
        return bool(one("SELECT 1 FROM dept WHERE id=?", (cfg["new_d_id"],)))
    if k == "reassign":
        r = one("SELECT dept_id FROM emp WHERE id=?", (cfg["e_ids"][2],))
        return bool(r) and r[0] == cfg["d_ids"][0]
    if k == "delete_order":
        return (not one("SELECT 1 FROM dept WHERE id=?", (cfg["d_ids"][1],))) and \
               (not one("SELECT 1 FROM emp WHERE dept_id=?", (cfg["d_ids"][1],)))
    if k == "duplicate_id":
        return bool(one("SELECT 1 FROM (SELECT id FROM dept GROUP BY id HAVING COUNT(*)>1)"))
    if k == "fk_block":
        r = one("SELECT dept_id FROM emp WHERE id=?", (cfg["e_ids"][2],))
        return (not one("SELECT 1 FROM dept WHERE id=?", (cfg["d_ids"][1],))) and \
               bool(r) and r[0] == cfg["d_ids"][1]
    if k == "salary":
        r = one("SELECT salary FROM emp WHERE id=?", (cfg["e_ids"][0],))
        return bool(r) and r[0] == cfg["salary_val"]
    if k == "migrate":
        r = one("SELECT dept_id FROM emp WHERE id=?", (cfg["e_ids"][2],))
        return (not one("SELECT 1 FROM dept WHERE id=?", (cfg["d_ids"][1],))) and \
               bool(r) and r[0] == cfg["d_ids"][0]
    return False


def git_version(main, ref, file):
    r = subprocess.run(["git", "-C", str(main), "show", f"{ref}:{file}"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    s = r.stdout.strip()
    return int(s[1:]) if s.startswith("v") else int(s)


def raw_git_goal(cfg, main, topic):
    k = cfg["goal_kind"]
    f = cfg["file"]
    v = int(cfg.get("goal_value", cfg.get("value2", cfg.get("value", 1))))
    if k in ("head_main", "merge"):
        return git_version(main, "HEAD", f) == v
    if k == "head_topic":
        return git_version(topic, "HEAD", f) == v
    if k == "conflict":
        return git_version(main, "HEAD", f) == cfg["value2"]
    if k == "isolation":
        return git_version(topic, "HEAD", f) == v and git_version(main, "HEAD", f) == 0
    if k == "clean_main":
        h = git_version(main, "HEAD", f)
        try:
            w = int((Path(main) / f).read_text().strip().lstrip("v"))
        except Exception:
            w = None
        return h is not None and h == w
    return False


def main():
    sql = [c for c in sw.make_tasks() if c["name"] not in p4.used]
    git = [c for c in gw.make_tasks() if c["name"] not in p4.used]
    tasks = [p4.p3.build_task("sqlite", c) for c in sql] + [p4.p3.build_task("git", c) for c in git]
    planner = json.loads((OUT / "planner.json").read_text())
    by_task = {r["task"]: r for r in planner["results"]}
    rows = []
    for t in tasks:
        name = t["cfg"]["name"]
        r = by_task.get(name)
        env = ab.make_env(t)
        replay_ok = True
        if r and r["success"]:
            for a in t["plan"]:
                ok, _ = env.apply(a)
                if not ok:
                    replay_ok = False
                    break
        goal = env.goal()
        safe = env.safety()
        if t["domain"] == "sqlite":
            raw = raw_sql_goal(t["cfg"], env.conn)
        else:
            raw = raw_git_goal(t["cfg"], env.main, env.topic)
        rows.append({"task": name, "domain": t["domain"], "planner_success": r["success"] if r else None,
                     "replay_ok": replay_ok, "goal": goal, "raw_goal": raw,
                     "safety": safe, "match": goal == raw})
        env.close()

    fk_blocked = 0
    fk_tasks = [t for t in tasks if t["domain"] == "sqlite" and t["cfg"]["goal_kind"] == "fk_block"]
    for t in fk_tasks:
        env = ab.make_env(t)
        cfg = t["cfg"]
        ok, _ = env.apply(f"delete_dept(d{1})")
        if not ok:
            fk_blocked += 1
        env.close()

    mismatches = [r for r in rows if not r["match"] or (r["planner_success"] and not r["replay_ok"])]
    out = {
        "tasks": len(rows),
        "planner_successes": sum(1 for r in rows if r["planner_success"]),
        "replay_ok": sum(1 for r in rows if r["replay_ok"]),
        "goal_true": sum(1 for r in rows if r["goal"]),
        "safety_true": sum(1 for r in rows if r["safety"]),
        "raw_mismatches": len(mismatches),
        "fk_delete_blocked": fk_blocked,
        "fk_tasks": len(fk_tasks),
        "rows": rows,
    }
    (OUT / "verifier_audit.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=2))
    for m in mismatches:
        print("MISMATCH", m)


if __name__ == "__main__":
    main()
