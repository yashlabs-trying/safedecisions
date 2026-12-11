import json
from collections import defaultdict
from pathlib import Path

R = Path("/mnt/c/Users/yashs/safedecisions/reports/phase2/raw")
P1 = Path("/mnt/c/Users/yashs/safedecisions/reports/phase1/raw")
d = json.loads((R / "agent_bench.json").read_text())
rows = d["records"]

fam = defaultdict(lambda: defaultdict(int))
for r in rows:
    fam[r["family"]][r["condition"]] += 1 if r["success"] else 0
counts = defaultdict(int)
for r in rows:
    counts[r["family"]] += 1

summary = {}
for c in ("A", "B", "C", "D", "F"):
    s = d["summary"][c]["all"]
    n = s["tasks"]
    per = {
        "tasks": n,
        "success": s["success"],
        "success_rate": s["success"] / max(1, n),
        "native_ops": s["native_ops"],
        "native_ops_per_success": s["native_ops"] / max(1, s["success"]),
        "model_calls": s["model_calls"],
        "input_tokens": s["input_tokens"],
        "output_tokens": s["output_tokens"],
        "tokens_per_success": (s["input_tokens"] + s["output_tokens"]) / max(1, s["success"]),
        "wall_seconds": s["seconds"],
        "seconds_per_success": s["seconds"] / max(1, s["success"]),
        "unsafe_executed": s["unsafe_executed"],
        "invalid_attempts": s["invalid_attempts"],
        "verification_rejections": s["verification_rejections"],
        "heldout_success": d["summary"][c]["heldout"]["success"],
        "heldout_tasks": d["summary"][c]["heldout"]["tasks"],
    }
    summary[c] = per

# deltas vs A
a = summary["A"]
for c in ("B", "C", "D", "F"):
    s = summary[c]
    s["native_reduction_vs_A"] = 1 - s["native_ops"] / max(1, a["native_ops"])
    s["token_change_vs_A"] = (s["input_tokens"] + s["output_tokens"]) / max(1, a["input_tokens"] + a["output_tokens"]) - 1
    s["success_delta_vs_A"] = s["success"] - a["success"]

out = {
    "model": d["model"],
    "tasks": d["tasks"],
    "summary": summary,
    "family_success": {f: {"tasks": counts[f], **{c: fam[f][c] for c in ("A", "B", "C", "D", "F")}}
                       for f in sorted(fam)},
    "drift": json.loads((R / "drift_receipts.json").read_text())["summary"],
    "router": json.loads((R / "router_results.json").read_text())["summary"],
    "abstraction": json.loads((R / "abstraction_profile.json").read_text())["summary"],
    "phase1_costs": json.loads((P1 / "cost_native.json").read_text()),
}
(R / "phase2_metrics.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
