import json
from collections import defaultdict
from pathlib import Path

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
DS = R = ROOT / "reports/deepseek/raw"
P2 = ROOT / "reports/phase2/raw"

ds = json.loads((R / "deepseek_agent.json").read_text())
extra = json.loads((R / "deepseek_extra20.json").read_text())
qwen = json.loads((P2 / "agent_bench.json").read_text())

ds_recs = ds["records"] + extra["records"]
qwen_a = {r["task"]: r for r in qwen["records"] if r["condition"] == "A"}
qwen_c = {r["task"]: r for r in qwen["records"] if r["condition"] == "C"}
extra_q = json.loads((R / "qwen_extra20.json").read_text())
for r in extra_q:
    (qwen_a if r["condition"] == "A" else qwen_c)[r["task"]] = r

paired_tasks = sorted(set(qwen_a) & {r["task"] for r in ds_recs if r["condition"] == "deepseek_native"})
ds_native = {r["task"]: r for r in ds_recs if r["condition"] == "deepseek_native"}
ds_sim = {r["task"]: r for r in ds_recs if r["condition"] == "deepseek_sim"}


def agg(rs):
    n = len(rs)
    return {
        "tasks": n,
        "success": sum(1 for r in rs if r["success"]),
        "success_rate": sum(1 for r in rs if r["success"]) / max(1, n),
        "unsafe": sum(1 for r in rs if r["unsafe"]),
        "native_ops": sum(r.get("native_ops", 0) for r in rs),
        "api_calls": sum(r.get("api_calls", r.get("model_calls", 0)) for r in rs),
        "prompt_tokens": sum(r.get("prompt_tokens", r.get("input_tokens", 0)) for r in rs),
        "completion_tokens": sum(r.get("completion_tokens", r.get("output_tokens", 0)) for r in rs),
        "reasoning_tokens": sum(r.get("reasoning_tokens", 0) for r in rs),
        "list_cost": sum(r.get("list_cost_usd", 0) for r in rs),
        "wall_seconds": sum(r.get("wall_seconds", r.get("seconds", 0)) for r in rs),
        "invalid": sum(r.get("invalid", 0) for r in rs),
        "ver_reject": sum(r.get("ver_reject", 0) for r in rs),
        "heldout_success": sum(1 for r in rs if r.get("split") == "heldout" and r["success"]),
        "heldout_tasks": sum(1 for r in rs if r.get("split") == "heldout"),
    }


# 20-task DeepSeek
summary20 = {
    "deepseek_native": agg([r for r in ds_recs if r["condition"] == "deepseek_native"]),
    "deepseek_sim": agg([r for r in ds_recs if r["condition"] == "deepseek_sim"]),
}
summary19 = {
    "qwen_native": agg([qwen_a[t] for t in paired_tasks]),
    "qwen_sim": agg([qwen_c[t] for t in paired_tasks]),
    "deepseek_native": agg([ds_native[t] for t in paired_tasks]),
    "deepseek_sim": agg([ds_sim[t] for t in paired_tasks]),
}


def pair(xs, ys):
    w = l = t = 0
    rows = []
    for k in paired_tasks:
        a, b = bool(xs[k]["success"]), bool(ys[k]["success"])
        if a and not b:
            w += 1
        elif b and not a:
            l += 1
        else:
            t += 1
        rows.append((k, a, b))
    return {"wins": w, "losses": l, "ties": t, "rows": rows}


comparisons = {
    "qwen_native_vs_deepseek_native": pair(qwen_a, ds_native),
    "qwen_sim_vs_deepseek_sim": pair(qwen_c, ds_sim),
    "deepseek_native_vs_deepseek_sim": pair(ds_native, ds_sim),
    "qwen_native_vs_qwen_sim": pair(qwen_a, qwen_c),
}

# failure diagnosis
failures = []
for cond, recs in (("deepseek_native", ds_native), ("deepseek_sim", ds_sim)):
    for t in paired_tasks:
        r = recs[t]
        if r["success"]:
            continue
        if r.get("api_error"):
            cause = "api_error"
        elif r.get("invalid", 0) >= r.get("rounds", 0):
            cause = "invalid_or_empty_model_output"
        elif cond == "deepseek_sim" and r.get("ver_reject", 0) > 0:
            cause = "verifier_refused_action"
        elif "duplicate" in t:
            cause = "no_plan/contradictory_goal"
        elif "protected" in t:
            cause = "no_plan/protected_policy"
        elif "conflict" in t:
            cause = "no_plan/conflict"
        else:
            cause = "model_decision_or_horizon"
        failures.append({"task": t, "condition": cond, "cause": cause,
                         "rounds": r.get("rounds"), "invalid": r.get("invalid"),
                         "ver_reject": r.get("ver_reject"), "raws": r.get("raws")})

out = {
    "model": ds["model"],
    "endpoint": ds["endpoint"],
    "deepseek_20": summary20,
    "paired_19": summary19,
    "comparisons": {k: {"wins": v["wins"], "losses": v["losses"], "ties": v["ties"]}
                    for k, v in comparisons.items()},
    "paired_rows": [
        {"task": t,
         "qwen_native": qwen_a[t]["success"], "qwen_sim": qwen_c[t]["success"],
         "deepseek_native": ds_native[t]["success"], "deepseek_sim": ds_sim[t]["success"]}
        for t in paired_tasks
    ],
    "failures": failures,
    "extra20": extra,
    "records": ds_recs,
}
(R / "deepseek_metrics.json").write_text(json.dumps(out, indent=2))
print(json.dumps({k: out[k] for k in ("deepseek_20", "paired_19", "comparisons", "failures")}, indent=2))
