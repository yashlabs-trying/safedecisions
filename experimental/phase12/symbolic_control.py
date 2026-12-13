"""Control for inference expenditure. Same active selection as F, no neural prior."""

import random

from discovery import Budget, Learner
from evaluate import (
    LIMITS,
    counts,
    evaluate,
    load,
    log,
    partition,
    probe,
    public,
    train,
)


def run():
    done = {r["i"] for r in load("symbolic")}
    for i in range(24):
        if i in done:
            continue
        s = public(i)
        pool, test = partition(s)
        obj = Learner(s, "F")
        oracle = [probe(i, x, a, random.Random(12000 + j)) for j, (x, a) in enumerate(test)]
        rng = random.Random(331)
        curve = []
        ms = 0
        for limit in LIMITS:
            if limit:
                m = train(i, obj, pool, Budget(s["actions"], maximum=limit - len(obj.audit)), rng)
                ms += m["ms"]
            answers = evaluate(i, obj, test, oracle)
            curve.append(dict(limit=limit, spent=len(obj.audit), **counts(answers)))
        log("symbolic", {"i": i, "curve": curve, "ms": ms})


if __name__ == "__main__":
    run()
