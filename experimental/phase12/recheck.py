"""Post-evaluation audit. The original test set is no longer blind.
Forecast before any additional readback. Then pay for every confirmation.
"""

import json
import random
import time
from collections import Counter

from discovery import Budget, Learner, Store
from evaluate import OUT, ROOT, counts, evaluate, load, partition, probe, public, train
from runtime import Runtime


def main():
    records = []
    store = Store(ROOT / "target/p12/v2.sqlite")
    for r in load("results"):
        if r["development"] or r["partial"]:
            continue
        i = r["i"]
        s = public(i)
        pool, test = partition(s)
        model = Learner(s)
        rng = random.Random(331)
        budget = Budget(s["actions"])
        cost = train(i, model, pool, budget, rng)
        truth = [
            None if q["expected"] is None else tuple(q["expected"])
            for q in r["modes"]["F"]["answers"]
        ]
        before = counts(evaluate(i, model, test, truth))
        assert not before["verified"]
        checkpoint = store.save(model)
        # Independent fresh readback, even for unchanged forecasts.
        t = time.monotonic()
        calls = 0
        rounds = []
        while budget.left:
            previous = model.revision.copy()
            pending = [q for q in test if q not in model.confirmed]
            if not pending:
                break
            for x, a in pending:
                if not budget.left:
                    break
                budget.charge(a)
                model.observe(x, a, probe(i, x, a, rng))
                calls += 1
            rounds.append(len(pending))
            if model.revision == previous:
                break
        after = counts(evaluate(i, model, test, truth))
        assert after["verified_wrong"] == 0
        setup = time.monotonic()
        rt = Runtime(model)
        init = time.monotonic() - setup
        values = Counter()
        start = time.perf_counter()
        for _ in range(20):
            for (x, a), expected in zip(test, truth):
                row = rt.query(x, a)
                values[row["level"]] += 1
                if row["status"] == "VERIFIED":
                    assert row["predicted"] == expected
        duration = time.perf_counter() - start
        version = store.save(model)
        restored = store.restore(s, version)
        assert restored.live == model.live and restored.confirmed == model.confirmed
        assert store.restore(s, checkpoint).audit == model.audit[: cost["probes"]]
        records.append(
            {
                "i": i,
                "name": s["name"],
                "before": before,
                "after": after,
                "confirm_calls": calls,
                "training": cost,
                "extra_rounds": rounds,
                "expanded": sorted(model.expanded),
                "rules": model.snapshot()["rules"],
                "extra_history": model.audit[cost["probes"] :],
                "levels": dict(values),
                "init_ms": init * 1000,
                "audit_ms": (setup - t) * 1000,
                "repeat_ms": duration * 1000,
            }
        )
    store.db.close()
    assert len(records) == 16
    (OUT / "posthoc.json").write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    main()
