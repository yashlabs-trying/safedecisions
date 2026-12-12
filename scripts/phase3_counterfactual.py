"""Counterfactual comparison (existing engine) on a sealed-task sample."""
import json
from pathlib import Path

import agent_bench as ab
import phase3_suite as p3

OUT = Path("/mnt/c/Users/yashs/safedecisions/reports/phase3/raw")
tasks = p3.select()[:5]
rows = []
for t in tasks:
    actions = t["palette"][:6]
    r = ab.cli("compare", t["spec"], "--actions", ";".join(actions),
               "--horizon", "2", "--budget", "5000")
    if not r:
        rows.append({"task": t["cfg"]["name"], "error": "compare failed"})
        continue
    alts = r.get("alternatives", [])
    valid = [a for a in alts if a.get("valid")]
    rows.append({
        "task": t["cfg"]["name"],
        "actions": actions,
        "valid_alternatives": len(valid),
        "unsafe_now": sum(1 for a in alts if a.get("unsafe_now")),
        "unsafe_reachable": sum(1 for a in alts if a.get("unsafe_reachable")),
        "best_reward": max([a.get("best_reward") for a in valid if a.get("best_reward") is not None] or [None]),
        "complete": sum(1 for a in alts if a.get("complete")),
        "alternatives": alts,
    })
out = {"tasks": len(rows), "rows": rows}
(OUT / "counterfactual.json").write_text(json.dumps(out, indent=2))
print(json.dumps({"tasks": len(rows), "valid_mean": sum(r.get("valid_alternatives", 0) for r in rows) / max(1, len(rows)),
                  "unsafe_now_total": sum(r.get("unsafe_now", 0) for r in rows)}, indent=2))
