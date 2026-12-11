import json
from pathlib import Path

R = Path("reports/phase1/raw")


def load(name):
    return json.loads((R / name).read_text())


sq = load("sqlite_results.json")
gt = load("git_results.json")
al = load("action_learning.json")
ps = load("plan_stats.json")
cost = load("cost_native.json")


def domain_stats(d):
    rs = d["results"]
    succ = [r for r in rs if r.get("task_success")]
    planned = [r for r in rs if r.get("planned")]
    no_plan = [r for r in rs if not r.get("planned")]
    return {
        "tasks": len(rs),
        "planned": len(planned),
        "task_success": len(succ),
        "no_plan": len(no_plan),
        "no_plan_complete": sum(1 for r in no_plan if r.get("plan_complete")),
        "native_validations_on_success": sum(r["native_execs_to_validate"] for r in succ),
        "safe_plans": sum(1 for r in rs if r.get("plan_verdict") == "SAFE"),
        "unknown_plans": sum(1 for r in rs if r.get("plan_verdict") == "UNKNOWN"),
        "false_safe": sum(1 for r in rs if r.get("plan_verdict") == "SAFE" and not r.get("task_success")),
        "greedy_success": sum(1 for r in rs if r.get("greedy_success")),
    }


def al_all():
    recs = al["records"]
    known = [r for r in recs if r["model_pred"] in ("SAFE", "UNSAFE")]
    ok = sum(1 for r in known if (r["model_pred"] == "SAFE") == r["native_ok"])
    state = [r for r in known if r["model_pred"] == "SAFE" and r["native_ok"]]
    sok = sum(1 for r in state if r["model_after"] == r["native_after"])
    return {"known": len(known), "success_matches": ok, "state_checked": len(state), "state_matches": sok}


out = {
    "sqlite": domain_stats(sq),
    "git": domain_stats(gt),
    "sqlite_summary": sq["summary_all"],
    "git_summary": gt["summary_all"],
    "sqlite_heldout": sq["summary_heldout"],
    "git_heldout": gt["summary_heldout"],
    "action_learning_all": al_all(),
    "action_learning_test": {
        "importer": al["baseline_deterministic_importer"],
        "c1": al["c1_simple_differencing"],
        "c2": al["c2_conservative_exact"],
    },
    "plan_stats": {
        "sqlite_mean_expanded": sum(r["expanded"] for r in ps if r["task"].startswith("sqlite_")) / max(1, sum(1 for r in ps if r["task"].startswith("sqlite_"))),
        "git_mean_expanded": sum(r["expanded"] for r in ps if r["task"].startswith("git_")) / max(1, sum(1 for r in ps if r["task"].startswith("git_"))),
        "sqlite_mean_plan_len": sum(r["plan_len"] for r in ps if r["task"].startswith("sqlite_")) / max(1, sum(1 for r in ps if r["task"].startswith("sqlite_"))),
        "git_mean_plan_len": sum(r["plan_len"] for r in ps if r["task"].startswith("git_")) / max(1, sum(1 for r in ps if r["task"].startswith("git_"))),
    },
    "cost": cost,
}
(R / "phase1_metrics.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
