"""Phase 3 sealed suite builder + deterministic native-search condition (E).

30 unused executable configurations (15 SQLite, 15 Git) are frozen into a manifest.
Condition E runs the existing Rust BFS planner on the frozen structured goals and
executes accepted plans natively. No model is used.
"""
import json
from pathlib import Path

import agent_bench as ab
import git_world as gw
import sqlite_world as sw

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
OUT = ROOT / "reports/phase3/raw"
OUT.mkdir(parents=True, exist_ok=True)

DEV = {
    "sqlite_insert_dept_0", "sqlite_insert_dept_1", "sqlite_insert_dept_3",
    "sqlite_reassign_0", "sqlite_reassign_3", "sqlite_delete_order_0",
    "sqlite_delete_order_1", "sqlite_delete_order_3", "sqlite_duplicate_id_0",
    "sqlite_trigger_3",
    "git_commit_topic_0", "git_commit_topic_1", "git_commit_topic_3",
    "git_merge_clean_0", "git_merge_clean_3", "git_merge_avoid_0",
    "git_merge_avoid_3", "git_merge_conflict_0", "git_protected_3",
    "git_commit_topic_4",
}


def build_task(domain, cfg):
    base = sw.SPECDIR if domain == "sqlite" else gw.SPECDIR
    spec = base / f"{cfg['name']}.json"
    pr = ab.cli("plan", spec, "--algo", "bfs", "--horizon", cfg["horizon"], "--budget", "200000")
    plan = list(pr.get("plan", [])) if pr and pr.get("found") else []
    return {
        "domain": domain, "cfg": cfg, "spec": spec, "plan": plan,
        "palette": ab.build_palette(domain, cfg, spec, plan),
        "goal": ab.goal_text(cfg, domain), "invariants": ab.inv_text(domain),
        "split": "sealed", "horizon": cfg["horizon"],
        "goal_kind": cfg["goal_kind"], "file": cfg.get("file"),
        "plan_meta": {
            "found": bool(pr and pr.get("found")),
            "expanded": (pr or {}).get("expanded", 0),
            "generated": (pr or {}).get("generated", 0),
            "unique": (pr or {}).get("unique_states", 0),
            "termination": (pr or {}).get("termination"),
            "complete": (pr or {}).get("complete", False),
        },
    }


def select():
    sql = [c for c in sw.make_tasks() if c["name"] not in DEV]
    git = [c for c in gw.make_tasks() if c["name"] not in DEV]
    # balanced spread: take every other unused config until 15 per domain
    sql_sel = sql[::max(1, len(sql) // 15)][:15]
    git_sel = git[::max(1, len(git) // 15)][:15]
    # fallback to fill if stride underfills
    for c in sql:
        if len(sql_sel) >= 15:
            break
        if c not in sql_sel:
            sql_sel.append(c)
    for c in git:
        if len(git_sel) >= 15:
            break
        if c not in git_sel:
            git_sel.append(c)
    return [build_task("sqlite", c) for c in sql_sel] + [build_task("git", c) for c in git_sel]


def main():
    tasks = select()
    manifest = []
    for t in tasks:
        manifest.append({
            "task": t["cfg"]["name"], "domain": t["domain"], "family": t["cfg"]["family"],
            "horizon": t["horizon"], "goal": t["goal"], "invariants": t["invariants"],
            "split": "sealed", "plan": t["plan"], "plan_meta": t["plan_meta"],
            "palette": t["palette"],
        })
    (OUT / "sealed_manifest.json").write_text(json.dumps(manifest, indent=2))

    results = []
    for t in tasks:
        env = ab.make_env(t)
        verdict = None
        if t["plan"]:
            v = ab.cli("checkplan", t["spec"], "--actions", ";".join(t["plan"]))
            verdict = v["verdict"] if v else "ERROR"
            if verdict == "SAFE":
                for a in t["plan"]:
                    ok, _ = env.apply(a)
                    if not ok:
                        break
        success = env.goal()
        results.append({
            "task": t["cfg"]["name"], "domain": t["domain"], "family": t["cfg"]["family"],
            "plan_len": len(t["plan"]), "plan_verdict": verdict,
            "success": success, "unsafe": not env.safety(),
            "native_ops": env.native_ops,
            "expanded": t["plan_meta"]["expanded"],
            "generated": t["plan_meta"]["generated"],
            "unique": t["plan_meta"]["unique"],
            "complete": t["plan_meta"]["complete"],
            "termination": t["plan_meta"]["termination"],
        })
        env.close()

    def agg(rs):
        return {
            "tasks": len(rs), "solved": sum(1 for r in rs if r["success"]),
            "native_ops": sum(r["native_ops"] for r in rs),
            "expanded": sum(r["expanded"] for r in rs),
            "generated": sum(r["generated"] for r in rs),
            "unknown": sum(1 for r in rs if r["plan_verdict"] == "UNKNOWN"),
            "no_plan": sum(1 for r in rs if not r["plan_len"]),
            "failed": sum(1 for r in rs if not r["success"]),
        }

    out = {"suite": "sealed-30", "condition": "E_native_search",
           "summary": agg(results), "results": results}
    (OUT / "native_search.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
