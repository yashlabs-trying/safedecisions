"""Same held-out cells, no counterfactual privilege and no challenge reruns."""

import json, random
from common import stamp, cost
from fixtures13 import P
from evaluate import partition, public, train, Budget, Learner, probe, counts, evaluate


def run():
    results = []
    for r in json.loads((P / "historical.json").read_text()):
        if r["mode"] != "F":
            continue
        t = stamp()
        i = r["i"]
        s = public(i)
        pool, test = partition(s)
        rng = random.Random(331)
        m = Learner(s)
        acquisition = train(i, m, pool, Budget(s["actions"]), rng)
        expected = [
            tuple(q["expected"]) if q["expected"] is not None else None
            for q in r["answers"]
        ]
        forecasts = evaluate(i, m, test, expected)
        init = cost(t)
        # Per-session exact observations are immutable, separate from mutable hypotheses.
        table = {}
        revision = (s["name"], s["version"], json.dumps(s, sort_keys=True))
        start = stamp()
        for x, a in test:
            y = probe(i, x, a, rng)
            m.observe(x, a, y)
            table[revision, x, a] = y
        cold = cost(start)
        assert len(table) == len(test)
        times = []
        for _ in range(5):
            t = stamp()
            for _ in range(20):
                cached = [table[revision, x, a] for x, a in test]
            hot = cost(t)
            t = stamp()
            direct = [probe(i, x, a, rng) for x, a in test]
            times.append(dict(hot=hot, direct=cost(t)))
            assert direct == cached == expected
        assert all(m.predict(x, a)[0] == y for (x, a), y in zip(test, expected))
        results.append(
            dict(
                i=i,
                acquisition=acquisition,
                init=init,
                cold=cold,
                times=times,
                n=len(test),
                first=counts(forecasts),
                prediction_ns=sum(q["ns"] for q in forecasts),
                changes=m.audit[len(m.audit) - len(test) :],
            )
        )
    (P / "matched.json").write_text(json.dumps(results, indent=1) + "\n")


if __name__ == "__main__":
    run()
