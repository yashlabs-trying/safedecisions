"""Test C: observation-budget curve for the actual Phase-15 constructor family."""
import json, random, tempfile, time
from pathlib import Path
from common import save, pct, SEED, stats
from test_b_auto import make_task, setup, discover, ir_model, Native, execute_plan

BUDGETS = [0, 1, 5, 10, 20, 50, 100]


def main():
    rng = random.Random(SEED + 700)
    tasks = [make_task(i, rng) for i in range(24)]
    native = Native(); records = []; t0 = time.perf_counter()
    try:
        for budget in BUDGETS:
            for t in tasks:
                opaque = [x for x, v in t["nodes"].items() if v["opaque"] and x in t["required"]]
                can = budget // 3
                cal = set(sorted(opaque)[:can])
                enc = {x: t["nodes"][x]["polarity"] for x in cal}
                probes = 3 * len(cal)
                rec = dict(budget=budget, id=t["id"], probe_observations=probes,
                           opaque_required=len(opaque), calibrated=len(cal))
                with tempfile.TemporaryDirectory() as d:
                    root = Path(d); setup(root, t)
                    try:
                        info = discover.scan(root, t["target"], False)
                        rec["coverage"] = 1
                        rec["nodes"] = len(info["nodes"]); rec["edges"] = sum(len(v["needs"]) for v in info["nodes"].values())
                        graph, commands = ir_model.lower(info, enc)
                        res = native.solve(graph)
                        rec["found"] = bool(res.get("found"))
                        if res.get("found"):
                            plan = [commands[j] for j in res["path"]]
                            v = execute_plan(root, t, plan)
                            rec["verified"] = bool(v["ok"])
                        else:
                            rec["verified"] = False
                    except Exception as e:
                        rec["coverage"] = 0; rec["error"] = str(e); rec["verified"] = False
                # Effect forecast accuracy on required opaque nodes in closure.
                rec["effect_forecasts"] = len(opaque)
                rec["effect_correct"] = sum(1 for x in opaque if (enc.get(x, 0) == t["nodes"][x]["polarity"]))
                rec["wrong_accepted_effects"] = rec["effect_forecasts"] - rec["effect_correct"]
                records.append(rec)
    finally:
        native.close()
    summary = dict(results=records, by_budget={}, wall_seconds=time.perf_counter() - t0)
    for b in BUDGETS:
        rs = [r for r in records if r["budget"] == b]
        ver = sum(1 for r in rs if r.get("verified"))
        eff = sum(r["effect_correct"] for r in rs); effn = sum(r["effect_forecasts"] for r in rs)
        summary["by_budget"][str(b)] = dict(
            runs=len(rs), verified=ver, verified_pct=pct(ver, len(rs)),
            coverage_runs=sum(r.get("coverage", 0) for r in rs),
            probe_observations=sum(r["probe_observations"] for r in rs),
            effect_accuracy_pct=pct(eff, effn), effect_n=effn,
            hallucinated_accepted_effects=sum(r["wrong_accepted_effects"] for r in rs),
            prediction_coverage_pct=pct(sum(r.get("coverage", 0) for r in rs), len(rs)),
        )
    save("test_c_data.json", summary)
    print(json.dumps(summary["by_budget"], indent=1))


if __name__ == "__main__":
    main()
