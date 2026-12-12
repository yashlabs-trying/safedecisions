"""Phase 4 suite: 30 new tasks = all executable configs not used in Phase 2/3."""
import json
from pathlib import Path

import agent_bench as ab
import git_world as gw
import sqlite_world as sw
import phase3_suite as p3

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
OUT = ROOT / "reports/phase4/raw"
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
sealed3 = {r["task"] for r in json.loads(
    (ROOT / "reports/phase3/raw/sealed_manifest.json").read_text())}
used = DEV | sealed3


def run_planner(t):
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
    res = {
        "task": t["cfg"]["name"], "domain": t["domain"], "family": t["cfg"]["family"],
        "plan_len": len(t["plan"]), "plan_verdict": verdict,
        "success": success, "unsafe": not env.safety(), "native_ops": env.native_ops,
        "expanded": t["plan_meta"]["expanded"], "generated": t["plan_meta"]["generated"],
        "unique": t["plan_meta"]["unique"], "complete": t["plan_meta"]["complete"],
        "termination": t["plan_meta"]["termination"],
    }
    env.close()
    return res


def main():
    sql = [c for c in sw.make_tasks() if c["name"] not in used]
    git = [c for c in gw.make_tasks() if c["name"] not in used]
    cfgs = sql + git
    assert len(cfgs) == 30, f"expected 30 unused configs, got {len(cfgs)}"
    tasks = [p3.build_task("sqlite", c) for c in sql] + [p3.build_task("git", c) for c in git]
    manifest = []
    for t in tasks:
        manifest.append({
            "task": t["cfg"]["name"], "domain": t["domain"],
            "category": "database" if t["domain"] == "sqlite" else "git",
            "family": t["cfg"]["family"], "horizon": t["horizon"],
            "goal": t["goal"], "invariants": t["invariants"],
            "plan": t["plan"], "plan_meta": t["plan_meta"], "palette": t["palette"],
            "difficulty": ("moderate" if t["horizon"] <= 1 else
                           "difficult" if t["horizon"] == 2 else "advanced"),
        })
    (OUT / "phase4_manifest.json").write_text(json.dumps(manifest, indent=2))

    results = [run_planner(t) for t in tasks]
    summary = {
        "tasks": len(results), "solved": sum(1 for r in results if r["success"]),
        "native_ops": sum(r["native_ops"] for r in results),
        "expanded": sum(r["expanded"] for r in results),
        "generated": sum(r["generated"] for r in results),
        "unknown": sum(1 for r in results if r["plan_verdict"] == "UNKNOWN"),
        "no_plan": sum(1 for r in results if not r["plan_len"]),
        "unsafe": sum(1 for r in results if r["unsafe"]),
        "by_domain": {
            d: {"tasks": sum(1 for r in results if r["domain"] == d),
                "solved": sum(1 for r in results if r["domain"] == d and r["success"])}
            for d in ("sqlite", "git")
        },
    }
    out = {"condition": "phase3_native_planner", "summary": summary, "results": results}
    (OUT / "planner.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
