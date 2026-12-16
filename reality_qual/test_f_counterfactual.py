"""Test F: counterfactual prediction given supplied models, and causal-discovery status."""
import json, random, statistics, time
from common import Driver, save, pct, SEED
from worlds import WORLDS, make_schedule, replay, check_world


def main():
    drv = Driver(); rng = random.Random(SEED + 4000); rows = []; t0 = time.perf_counter()
    try:
        for w in WORLDS:
            labels = w.labels()
            for i in range(50):
                prefix = make_schedule(w, rng.randint(0, 8), SEED + 5000 + i)
                intervention = rng.choice(labels)
                sched = prefix + [intervention]
                truth = replay(w, sched)
                rec = dict(world=w.family, seed=SEED + 5000 + i, prefix_len=len(prefix), intervention=intervention,
                           observed_truth_accepted=truth[-1]["accepted"])
                for mode in ("exact", "partial"):
                    r = drv.request({"op": "run", "domain": w.spec(mode), "trajectory": sched, "engine": "incremental"})
                    ok = bool(r.get("ok")) and len(r.get("steps", [])) == len(truth)
                    exact_match = False; reason = None
                    if ok:
                        exact_match = all(not check_world(w, e, g) for g, e in zip(r["steps"], truth))
                    else:
                        reason = r.get("error") or r.get("stage")
                    truth_rejected = not truth[-1]["accepted"]
                    # A rejection of the final, truth-invalid intervention is a correct refusal.
                    refused_final = (not ok) and r.get("stage") == "step" and r.get("at") == len(prefix)
                    correct = exact_match if not truth_rejected else refused_final
                    rec[mode] = dict(correct=bool(correct), emitted=ok, refused_final=bool(refused_final),
                                     truth_rejected=truth_rejected, reason=reason,
                                     predicted_final=(r.get("steps", [{}])[-1].get("state") if r.get("steps") else None),
                                     true_final=truth[-1]["state"])
                rows.append(rec)
    finally:
        drv.close()
    summary = dict(queries=len(rows), arms={}, rows=rows, wall_seconds=time.perf_counter() - t0,
                   automatic_causal_discovery="NOT IMPLEMENTED: no rule-induction or causal-identification component exists; models must be supplied as Graph IR. Phase-15 discovery only specializes a human-defined activation grammar.")
    for mode in ("exact", "partial"):
        rs = [r for r in rows if r[mode]["correct"]]
        summary["arms"][mode] = dict(queries=len(rows), correct=len(rs), correct_pct=pct(len(rs), len(rows)),
                                     emitted=sum(1 for r in rows if r[mode]["emitted"]),
                                     emitted_pct=pct(sum(1 for r in rows if r[mode]["emitted"]), len(rows)),
                                     valid_truth_queries=sum(1 for r in rows if not r[mode]["truth_rejected"]),
                                     valid_correct=sum(1 for r in rows if not r[mode]["truth_rejected"] and r[mode]["correct"]),
                                     invalid_queries=sum(1 for r in rows if r[mode]["truth_rejected"]),
                                     invalid_refused_correctly=sum(1 for r in rows if r[mode]["truth_rejected"] and r[mode]["correct"]),
                                     invalid_false_accept=sum(1 for r in rows if r[mode]["truth_rejected"] and r[mode]["emitted"]))
    save("test_f_counterfactual.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("rows",)}, indent=1))


if __name__ == "__main__":
    main()
