"""Freeze the split and scoring before running final. No scores fed to policies."""

import json, sys, itertools
from common import stamp, cost, schema
from fixtures13 import P, execute
from engine import Scope, Session
from discovery import Learner, Budget


def run(group, arm):
    t = stamp()
    first = group[0]
    d = first["domain"]
    scope = Scope(d, first["i"], 1, (first["epoch"],))
    calls = []

    def observe(x):
        y, c = execute(d, x, 1, first["limit"], first["hole"])
        calls.append([x, y, c])
        return y

    def current():
        return scope

    m = Session(
        scope,
        observe,
        reuse=arm != "noReuse",
        project=arm != "noScope",
        compose=arm != "noCompose",
        correct=arm != "noUpdate",
    )
    learner = None
    if arm == "p12":
        learner = Learner(schema())
        pool = [((x,), "advance") for x in range(16)]
        b = Budget(["advance"], maximum=16)
        while b.left:
            q = learner.next_query(pool, b)
            if not q:
                break
            a, op = q
            b.charge(op)
            y, ok = observe(a[0])
            learner.observe(a, op, (y,) if ok else None)
    elif arm not in ("frozen", "refresh", "demand"):
        m.learn(range(16), 16, current, rank=arm != "noRank", stop=arm != "noStop")
    setup = cost(t)
    learning = len(calls)
    seen = {a for a, y, c in calls}

    def predict(r):
        if r["level"] == 4:
            return None
        x, n = r["x"], r["steps"]
        if arm == "frozen":
            return (x + n, True)
        if learner:
            for _ in range(n):
                v = learner.predict((x,), "advance")[0]
                if v == "UNKNOWN":
                    return None
                if v is None:
                    return (x, False)
                x = v[0]
            return (x, True)
        return m.query(x, n, r["tag"], 128, current, confirm=False)[0]

    start = stamp()
    pre = list(map(predict, group))
    prediction = cost(start)
    rows = []
    for r, p in zip(group, pre):
        step = stamp()
        x, n = r["x"], r["steps"]
        online = predict(r)
        k = len(calls)
        status = "UNKNOWN"
        y = None
        if r["level"] != 4:
            if learner or arm == "noCompose" and n > 1:
                # Direct full trajectory observation, never relabel an unconfirmed P12 estimate.
                y, c = execute(d, x, n, first["limit"], first["hole"])
                calls.append([x, y, c, n])
                status = "VERIFIED"
            elif arm not in ("frozen", "refresh"):
                y, status = m.query(x, n, r["tag"], 128, current)
        rows.append(
            dict(
                x=x,
                n=n,
                level=r["level"],
                unseen=x not in seen,
                first=p,
                online=online,
                answer=y,
                status=status,
                probes=len(calls) - k,
                **cost(step),
            )
        )
    cold = cost(t)
    warm = None
    if arm not in ("p12", "refresh", "frozen", "noReuse", "noCompose"):
        start = stamp()
        for r, row in zip(group, rows):
            if r["level"] != 4:
                assert (
                    m.query(r["x"], r["steps"], r["tag"], len(m.calls), current)[0]
                    == row["answer"]
                )
        warm = cost(start)
    return dict(
        i=first["i"],
        epoch=first["epoch"],
        arm=arm,
        calls=calls,
        learning=learning,
        setup=setup,
        prediction=prediction,
        cold=cold,
        warm=warm,
        hits=m.hits,
        lookup=m.lookup_ns,
        updates=m.calls,
        rows=rows,
    )


def main(split):
    cases = [
        r
        for r in json.loads((P / "manifest.json").read_text())["cases"]
        if r["split"] == split
    ]
    path = P / (split + ".jsonl")
    done = (
        {
            tuple([r["i"], r["epoch"]])
            for r in map(json.loads, path.read_text().splitlines())
        }
        if path.exists()
        else set()
    )
    for k, items in itertools.groupby(cases, key=lambda r: (r["i"], r["epoch"])):
        if k in done:
            continue
        group = list(items)
        arms = "frozen refresh p12 demand noReuse noScope noCompose noRank noStop noUpdate full".split()
        offset = sum(k) % len(arms)
        results = [run(group, a) for a in arms[offset:] + arms[:offset]]
        oracle = [
            execute(r["domain"], r["x"], r["steps"], r["limit"], r["hole"])
            for r in group
        ]
        with path.open("a") as out:
            print(
                json.dumps(dict(i=k[0], epoch=k[1], results=results, oracle=oracle)),
                file=out,
            )
        print(split, k, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
