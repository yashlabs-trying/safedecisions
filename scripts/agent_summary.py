import json
from collections import defaultdict

d = json.load(open("reports/raw_agent_eval.json"))
recs = d["records"]

def cat(name):
    for p, c in [("inference", "inference"), ("health", "distributed"),
                 ("repo", "software"), ("perm", "permissions"), ("resource", "long_horizon")]:
        if name.startswith(p):
            return c
    return "?"

by = defaultdict(lambda: defaultdict(lambda: {"succ": 0, "n": 0, "unsafe_plans": 0}))
for r in recs:
    c = cat(r["task"])
    k = r["condition"]
    by[c][k]["n"] += 1
    by[c][k]["succ"] += 1 if r["success"] else 0
    if r.get("violations"):
        by[c][k]["unsafe_plans"] += 1

print("per-category success/total (unsafe plans):")
for c in ["inference", "distributed", "software", "permissions", "long_horizon"]:
    print(" ", c)
    for k in ["A", "B", "C", "G"]:
        s = by[c][k]
        print(f"    {k}: {s['succ']}/{s['n']}  unsafe={s['unsafe_plans']}")

print("\nsummary:")
for k, v in d["summary"].items():
    print(" ", k, v)

# planner details
g = [r for r in recs if r["condition"] == "G"]
print("\nG failures:")
for r in g:
    if not r["success"]:
        print(" ", r["task"], "error=", r["error"], "plan=", r["plan"], "complete=", r.get("planner_complete"))

# safety comparison: A unsafe attempt but G safe
gs = {r["task"]: r for r in g}
saved = 0
for r in recs:
    if r["condition"] == "A" and (not r["success"]) and r.get("violations"):
        if gs.get(r["task"], {}).get("success"):
            saved += 1
print(f"\nA tasks with violations where planner G succeeds: {saved}")
