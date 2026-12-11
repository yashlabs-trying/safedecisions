"""Multi-fidelity routing policy analysis (Phase 2).

This is a cost model over measured unit costs and actual task results; it does not
claim a native-search baseline (not implemented). It decides verification fidelity
for a known candidate plan.
"""
import json
from pathlib import Path

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
R = ROOT / "reports/phase2/raw"
P1 = ROOT / "reports/phase1/raw"

cost = json.loads((P1 / "cost_native.json").read_text())
plans = json.loads((P1 / "plan_stats.json").read_text())
sq = json.loads((P1 / "sqlite_results.json").read_text())
gt = json.loads((P1 / "git_results.json").read_text())

SIM_SQL = cost["model_us_per_step_sqlite"]
SIM_GIT = cost["model_us_per_step_git"]
NAT_SQL = cost["sqlite_native_action_us"]
NAT_GIT_COMMIT = cost["git_native_commit_us"]
COMPILE_SQL = cost["model_compile_ms_sqlite"] * 1000
COMPILE_GIT = cost["model_compile_ms_git"] * 1000
GUARD_GIT = 32000.0  # measured mean freshness check (µs)


def route(domain, horizon, unmodeled=False, candidate=False):
    if unmodeled:
        return "unknown"
    if domain == "sqlite" and horizon == 1 and candidate:
        return "direct_native_check"
    if domain == "sqlite":
        return "model_plan+native_verify"
    return "model_plan+model_verify"


def main():
    rows = []
    for r in plans:
        domain = "sqlite" if r["task"].startswith("sqlite_") else "git"
        spec = P1 / (("sqlite_specs" if domain == "sqlite" else "git_specs")) / f"{r['task']}.json"
        # horizon is available in the spec; fall back to 2
        try:
            h = json.loads(spec.read_text()).get("horizon", 2)
        except Exception:
            h = 2
        sim = SIM_SQL if domain == "sqlite" else SIM_GIT
        nat = NAT_SQL if domain == "sqlite" else NAT_GIT_COMMIT
        comp = COMPILE_SQL if domain == "sqlite" else COMPILE_GIT
        search = comp + r["expanded"] * sim
        model_verify = comp + r["expanded"] * sim + r["plan_len"] * sim
        native_verify = comp + r["expanded"] * sim + r["plan_len"] * nat
        adaptive = comp + r["expanded"] * sim + r["plan_len"] * min(sim, nat)
        exec_cost = r["plan_len"] * nat
        rows.append({
            "task": r["task"], "domain": domain, "horizon": h, "plan_len": r["plan_len"],
            "expanded": r["expanded"], "route": route(domain, h,
                                                       unmodeled=r["task"].startswith("sqlite_trigger")),
            "search_us": search, "model_verify_us": model_verify,
            "native_verify_us": native_verify, "adaptive_verify_us": adaptive,
            "exec_us": exec_cost,
            "adaptive_total_us": adaptive + exec_cost,
            "model_total_us": model_verify + exec_cost,
            "native_total_us": native_verify + exec_cost,
        })

    def agg(domain):
        rs = [r for r in rows if r["domain"] == domain]
        return {
            "tasks": len(rs),
            "routes": {k: sum(1 for r in rs if r["route"] == k) for k in
                       ("direct_native_check", "model_plan+native_verify", "model_plan+model_verify", "unknown")},
            "model_total_us": sum(r["model_total_us"] for r in rs),
            "adaptive_total_us": sum(r["adaptive_total_us"] for r in rs),
            "native_total_us": sum(r["native_total_us"] for r in rs),
            "mean_expanded": sum(r["expanded"] for r in rs) / max(1, len(rs)),
            "mean_plan_len": sum(r["plan_len"] for r in rs) / max(1, len(rs)),
        }

    summary = {
        "sqlite": agg("sqlite"),
        "git": agg("git"),
        "unit_costs": cost,
        "guard_git_us": GUARD_GIT,
        "note": "model_total includes compile + search + verification + final native execution; "
                "native_total uses native dry-run per plan action and is not a native search baseline",
    }
    out = {"summary": summary, "rows": rows}
    (R / "router_results.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
