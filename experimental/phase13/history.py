"""Replay both historical policies against fresh fixture calls."""

import json, random, subprocess, types, time, sys
from pathlib import Path
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase12"))
from evaluate import (
    Learner,
    Budget,
    probe,
    partition,
    public,
    load,
    train,
    evaluate,
    counts,
    OUT,
    digest,
)

P = Path("reports/phase13/raw")
old = types.ModuleType("historical")
exec(
    subprocess.check_output(
        ["git", "show", "8bce713:experimental/phase12/discovery.py"]
    ),
    old.__dict__,
)
priors = {
    r["schema"]: {a: q["rule"] for a, q in r["rules"].items() if q["rule"] is not None}
    for r in load("priors")
}
ledger = []
replay = []
for rec in json.loads((OUT / "posthoc.json").read_text()):
    i = rec["i"]
    s = public(i)
    pool, test = partition(s)
    assert set(pool).isdisjoint(test)
    truth = [probe(i, *q, random.Random(1)) for q in test]
    for mode, limit in [("E", 50), ("F", 25)]:
        m = old.Learner(s, mode, priors[digest(s)] if mode == "F" else None)
        cost = train(
            i, m, pool, Budget(s["actions"], maximum=limit), random.Random(331)
        )
        rows = evaluate(i, m, test, truth)
        replay.append(dict(i=i, mode=mode, cost=cost, answers=rows, **counts(rows)))
        if mode == "F":
            assert all(t["status"] == "VERIFIED" for t in rows)
            assert [t["correct"] for t in rows] == [
                t["correct"]
                for t in next(r for r in load("results") if r["i"] == i)["modes"]["F"][
                    "answers"
                ]
            ]
    m = Learner(s)
    rng = random.Random(331)
    train(i, m, pool, Budget(s["actions"]), rng)
    seen = {}
    for k, r in enumerate(rec["extra_history"]):
        q = (tuple(r["x"]), r["a"])
        x, a = q
        t = time.perf_counter_ns()
        c = time.process_time_ns()
        y = probe(i, x, a, rng)
        u = time.perf_counter_ns()
        m.observe(x, a, y)
        cpu = time.process_time_ns() - c
        end = time.perf_counter_ns()
        assert json.loads(json.dumps(m.audit[-1])) == r
        prior = seen.get(q)
        kind = (
            "redundant confirmation"
            if prior
            else "incorrect prediction"
            if r["discrepancy"]
            else "essential independent verification"
        )
        ledger.append(
            dict(
                id=len(ledger) + 1,
                i=i,
                ordinal=k + 1,
                kind=kind,
                prior=prior,
                invalidated=bool(prior),
                required=not prior,
                uncertainty="model revision only" if prior else "unobserved transition",
                decision_change=None,
                permission_flip=(r["prediction"] is None) != (y is None),
                proof_available=False,
                cheaper="reuse exact observation" if prior else None,
                probe_ns=u - t,
                update_ns=end - u,
                cpu_ns=cpu,
                **r,
            )
        )
        seen[q] = len(ledger)
    assert len(seen) == len(test)
for name, data in [("ledger", ledger), ("historical", replay)]:
    (P / (name + ".json")).write_text(json.dumps(data, indent=1) + "\n")
print(Counter(r["kind"] for r in ledger))
for mode in "EF":
    print(
        mode,
        [
            sum(
                r["cost"]["probes"] if f == "spent" else r[f]
                for r in replay
                if r["mode"] == mode
            )
            for f in ("spent", "correct", "verified_wrong")
        ],
    )
print([q for r in replay if r["mode"] == "F" for q in r["answers"] if not q["correct"]])
