"""Profile whether task-specific abstraction is worthwhile (Phase 2)."""
import json
from pathlib import Path

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
R = ROOT / "reports/phase2/raw"
P1 = ROOT / "reports/phase1/raw"


def main():
    rows = json.loads((P1 / "plan_stats.json").read_text())
    specs = {}
    for domain in ("sqlite", "git"):
        for p in (P1 / f"{domain}_specs").glob("*.json"):
            specs[p.stem] = json.loads(p.read_text())
    out = []
    for r in rows:
        domain = "sqlite" if r["task"].startswith("sqlite_") else "git"
        spec = specs.get(r["task"], {})
        out.append({
            "task": r["task"], "domain": domain,
            "expanded": r["expanded"], "generated": r["generated"],
            "unique_states": r["unique_states"], "plan_len": r["plan_len"],
            "actions": len(spec.get("actions", [])),
            "variables": len(spec.get("variables", [])),
        })

    def agg(rs):
        return {
            "tasks": len(rs),
            "max_expanded": max((r["expanded"] for r in rs), default=0),
            "mean_expanded": sum(r["expanded"] for r in rs) / max(1, len(rs)),
            "max_generated": max((r["generated"] for r in rs), default=0),
            "max_actions": max((r["actions"] for r in rs), default=0),
            "max_variables": max((r["variables"] for r in rs), default=0),
        }

    summary = {
        "sqlite": agg([r for r in out if r["domain"] == "sqlite"]),
        "git": agg([r for r in out if r["domain"] == "git"]),
        "decision": "DEFER",
        "reason": "search is tiny (max 34 states) and compile cost dominates; conservative "
                  "slicing would add a soundness risk with no measurable end-to-end benefit",
    }
    (R / "abstraction_profile.json").write_text(json.dumps({"summary": summary, "rows": out}, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
