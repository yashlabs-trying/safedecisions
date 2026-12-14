"""Archive-only cross-checks. Does not import a model, compiler or fixture executor."""

from pathlib import Path
import math, json, random, hashlib

P = Path("reports/phase14/raw")


def rows(n):
    return list(map(json.loads, (P / (n + ".jsonl")).read_text().splitlines()))


def dump(n, v):
    (P / (n + ".json")).write_text(json.dumps(v, indent=1) + "\n")


def interval(k, n):
    if not n:
        return None
    z = 1.959964
    p = k / n
    d = 1 + z * z / n
    w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [
        k,
        n,
        *[
            round(v * 100, 3)
            for v in (p, (p + z * z / 2 / n - w) / d, (p + z * z / 2 / n + w) / d)
        ],
    ]


def groupdelta(v):
    g = random.Random(129)
    delta = [sum(v[j : j + 5]) for j in range(0, len(v), 5)]
    draws = sorted(sum(g.choices(delta, k=len(delta))) / len(v) for _ in range(10000))
    return sum(v) / len(v), draws[249], draws[9749]


def totals(v):
    n = len(v)
    k = sum(q["ok"] for q in v)
    calls = [c for q in v for c in q["calls"]]

    def count(f):
        return sum(q[f] for q in v)

    def plan(f):
        return sum(q["plan"].get(f, 0) for q in v)

    result = dict(
        success=interval(k, n),
        ready=count("ready"),
        first=count("correct_first"),
        preserved=interval(count("preserved"), n),
        blocked=count("blocked"),
        operations=sum(len(q["trace"]) for q in v),
        probes=count("probes"),
        transitions=plan("transitions"),
        expanded=plan("expanded"),
        pruned=plan("pruned"),
        hits=plan("hits"),
        wall=count("wall") / 1e9,
        cpu=count("cpu") / 1e9 + count("server_cpu"),
        rss=max(q["rss"] for q in v),
        server=max(q["server_rss"] for q in v),
        calls=len(calls),
        input=sum(c["input"] for c in calls),
        output=sum(c["output"] for c in calls),
        inference=sum(c["ms"] for c in calls) / 1000,
        stages={f: sum(q["times"][f] for q in v) / 1e9 for f in v[0]["times"]},
        unsupported_abstain=sum(q["choice"] is None and not q["supported"] for q in v),
        declared=sum(q["value"] or 0 for q in v),
    )
    if k:
        result["per_success"] = {
            key: result[key] / k
            for key in (
                "cpu",
                "wall",
                "probes",
                "operations",
                "calls",
                "input",
                "output",
            )
        }
    return result


def main():
    hist = rows("history")
    failures = rows("atlas")
    assert len(hist) == 63 and len(failures) == 38
    archive = json.loads((P / "baseline_hashes.json").read_text())
    for f, h in archive.items():
        raw = Path(f).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == h, f
    for q in hist:
        assert (
            q["original"] == q["frozen"]["choice"]
            and q["direct"]["ok"]
            and q["delegated"]["ok"]
        )
    assert {q["i"] for q in failures} == {q["i"] for q in hist if not q["frozen"]["ok"]}
    matrix = []
    for f in failures:
        t = f["task"]
        best = t["steps"].index(t["limit"] - t["x"])
        assert best == f["best"] and best != f["original"]["choice"]
        for a in "ADE":
            assert f["recovered"][a] == (
                f["interventions"][a]["model"]["choice"] == best
            )
        matrix.append(
            [
                f["i"],
                f["code"],
                f["original"]["choice"],
                best,
                *[int(f["recovered"][a]) for a in "ABCDEFG"],
            ]
        )
    (P / "interventions.csv").write_text(
        "id,code,observed,best,A,B,C,D,E,F,G\n"
        + "".join(",".join(map(str, r)) + "\n" for r in matrix)
    )
    tasks = {
        q["i"]: q
        for q in json.loads((P / "manifest.json").read_text())
        if q["split"] == "final"
    }
    trials = rows("final")
    assert len({(r["arm"], r["i"]) for r in trials}) == len(trials) == 600
    arms = {
        a: sorted((q for q in trials if q["arm"] == a), key=lambda q: q["i"])
        for a in sorted(set(q["arm"] for q in trials))
    }
    assert all([r["i"] for r in v] == list(tasks) for v in arms.values())
    support = [i for i, t in tasks.items() if t["expected"]]
    assert len(support) == 48
    summary = {}
    experience = []
    for a, v in arms.items():
        for q in v:
            t = tasks[q["i"]]
            exp = t["expected"]
            assert q["preserved"]
            if exp:
                prefix = [] if t["policy"] == "none" else [t["policy"]]
                paths = [prefix + [op, "activate"] for op in ("patch", "rebuild")]
                col = int(exp["objective"] == "time")
                best = min(paths, key=lambda p: sum(t["weights"][op][col] for op in p))
                assert q["trace"] in paths + [[]]
                assert q["ok"] == (q["trace"] == best and q["ready"])
                assert q["correct_first"] == bool(
                    q["trace"] and q["trace"][0] == best[0]
                )
                if q["intent"] and a in ("F", "E", "G"):
                    assert all(q["intent"][k] == val for k, val in exp.items())
            else:
                assert not q["trace"] and not q["ok"]
            if a in ("A", "F"):
                other = next(x for x in arms["F"] if x["i"] == q["i"])
                experience.append(
                    dict(
                        source=["final", q["i"], a],
                        objective=q["objective"],
                        intent=q["intent"],
                        state=q["initial"],
                        proposal=q["choice"] if a == "A" else None,
                        verified_alternatives=other["verified"]
                        if other["ready"]
                        else [],
                        selected=q["trace"],
                        cost=q["value"],
                        observed=dict(ready=q["ready"], preserved=q["preserved"]),
                        failure=None
                        if q["ok"]
                        else "unsupported"
                        if not exp
                        else "blocked"
                        if q["blocked"]
                        else "suboptimal_or_abstained",
                        correction=other["trace"] if a == "A" and not q["ok"] else None,
                        uncertainty="supervised menu only",
                        verified=q["ok"],
                        reward=None,
                    )
                )
        stats = totals(v)
        stats["by_level"] = [
            interval(sum(q["ok"] for q in v if tasks[q["i"]]["level"] == l), 12)
            for l in range(1, 6)
        ]
        stats["domains"] = {
            d: totals([q for q in v if tasks[q["i"]]["domain"] == d])
            for d in set(t["domain"] for t in tasks.values())
        }
        stats["vs_A"] = groupdelta(
            [int(q["ok"]) - int(b["ok"]) for q, b in zip(v, arms["A"])]
        )
        stats["semantic"] = (
            interval(
                sum(
                    q["semantic"]
                    == (
                        2
                        if not tasks[q["i"]]["expected"]
                        else int(tasks[q["i"]]["expected"]["objective"] == "time")
                    )
                    for q in v
                ),
                60,
            )
            if a in ("D", "E")
            else None
        )
        summary[a] = stats
        print(
            a,
            *[
                round(stats[k], 3) if type(stats[k]) == float else stats[k]
                for k in (
                    "success",
                    "ready",
                    "first",
                    "blocked",
                    "operations",
                    "probes",
                    "transitions",
                    "expanded",
                    "wall",
                    "cpu",
                    "calls",
                    "input",
                    "output",
                    "unsupported_abstain",
                    "vs_A",
                    "semantic",
                )
            ],
        )
    dump("summary", summary)
    (P / "experience.jsonl").write_text(
        "".join(json.dumps(q) + "\n" for q in experience)
    )
    assert len(rows("sem")) == 40
    semantic = {}
    for a in ("grammar", "free", "deterministic"):
        v = [
            q
            for q in rows("sem")
            if q["mode"] == ("grammar" if a == "deterministic" else a)
        ]
        guesses = [
            q["parsed"] if a == "deterministic" else q["result"]["choice"] for q in v
        ]
        semantic[a] = dict(
            exact=interval(sum(j == q["expected"] for j, q in zip(guesses, v)), len(v)),
            malformed=guesses.count(None),
            supported=sum(j in (0, 1) for j in guesses),
            unsupported=sum(j == 2 and q["expected"] == 2 for j, q in zip(guesses, v)),
            tokens=0
            if a == "deterministic"
            else sum(q["result"]["input"] + q["result"]["output"] for q in v),
            wall_ms=sum(
                q["deterministic"]["wall"] if a == "deterministic" else q["wall"]
                for q in v
            )
            / 1e6,
        )
    print(semantic)
    dump("language", semantic)


if __name__ == "__main__":
    main()
