import json

d = json.load(open("reports/phase1/raw/git_results.json"))
for r in d["results"]:
    if r.get("family") == "merge_avoid":
        print(r["task"], "plan", r["plan"], "verdict", r["plan_verdict"],
              "replay", r["native_replay_ok"], "step", r["native_step_match"],
              "goal", r["native_goal_reached"])
    bad = [f for f in r.get("fidelity", {}).get("records", []) if f["match_success"] is False]
    if bad:
        print("  FID MISMATCH", r["task"], [(f["action"], f["predicted"], f["native_ok"]) for f in bad])
