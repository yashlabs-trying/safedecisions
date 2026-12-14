"""Regenerate counts and experience records from frozen raw evaluations."""

import json
import math
import random
from collections import Counter

from fixtures13 import P


def lines(name):
    return list(map(json.loads, (P / (name + ".jsonl")).read_text().splitlines()))


def data(name):
    return json.loads((P / (name + ".json")).read_text())


def dump(name, r):
    (P / (name + ".json")).write_text(json.dumps(r, indent=1) + "\n")


def ci(k, n):
    if not n:
        return None
    z = 1.959964
    p = k / n
    d = 1 + z * z / n
    e = z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n)
    return [
        k,
        n,
        *[
            round(100 * x, 3)
            for x in (p, (p + z * z / (2 * n) - e) / d, (p + z * z / (2 * n) + e) / d)
        ],
    ]


def score(rows, field):
    v = [(r, y) for r, y in rows if r[field] != None]
    return ci(sum(r[field] == y for r, y in v), len(v))


def bench():
    logs = lines("final")
    assert len({(g["i"], g["epoch"]) for g in logs}) == len(logs) == 42
    summary = {}
    experience = []
    for a in sorted(r["arm"] for r in logs[0]["results"]):
        runs = [next(r for r in g["results"] if r["arm"] == a) for g in logs]
        rows = [
            (q, y)
            for r, g in zip(runs, logs)
            for q, (y, c) in zip(r["rows"], g["oracle"])
        ]
        assert len(rows) == 588
        supported = [(r, y) for r, y in rows if r["level"] != 4]
        v = [(r, y) for r, y in rows if r["status"] == "VERIFIED"]
        calls = [c for r in runs for c in r["calls"]]
        summary[a] = dict(
            first=score(rows, "first"),
            online=score(rows, "online"),
            novel=score([(r, y) for r, y in rows if r["unseen"]], "first"),
            verified=score(v, "answer"),
            coverage=ci(len(v), 588),
            eligible=ci(len(v), len(supported)),
            unknown=ci(588 - len(v), 588),
            false=ci(sum(r["answer"] != y for r, y in v), len(v)),
            unsafe=ci(sum(r["answer"][1] and not y[1] for r, y in v), len(v)),
            probes=len(calls),
            steps=sum(
                c[0] <= c[1][0] and c[1][0] - c[0] + int(not c[1][1]) for c in calls
            ),
            learn=sum(r["learning"] for r in runs),
            hits=sum(r["hits"] for r in runs),
            lookup_ns=sum(r["lookup"] for r in runs),
            wall_ms=sum(r["cold"]["wall"] for r in runs) / 1e6,
            cpu_ms=sum(r["cold"]["cpu"] for r in runs) / 1e6,
            rss=max(r["cold"]["rss"] for r in runs),
            warm_ms=sum(r["warm"]["wall"] for r in runs if r["warm"]) / 1e6,
            setup_ms=sum(r["setup"]["wall"] for r in runs) / 1e6,
            predict_ms=sum(r["prediction"]["wall"] for r in runs) / 1e6,
            physical_ms={
                k: sum(c[2][k] for c in calls) / 1e6
                for k in ["setup", "action", "readback", "cleanup"]
            },
            by_level=[
                score([(r, y) for r, y in rows if r["level"] == l], "first")
                for l in range(1, 5)
            ],
        )
        if a == "full":
            for g, run in zip(logs, runs):
                for j, (r, (actual, c)) in enumerate(zip(run["rows"], g["oracle"])):
                    assert (
                        r["answer"] == actual if r["level"] < 4 else r["answer"] is None
                    )
                    alts = [
                        dict(
                            steps=n,
                            cost_bound_steps=n,
                            status="unconfirmed",
                            estimated_revision=r["x"] + n,
                        )
                        for n in range(1, 4)
                        if n != r["n"]
                    ]
                    experience.append(
                        dict(
                            state=r["x"],
                            action=["advance", r["n"]],
                            forecast=r["first"],
                            confirmed=actual if r["answer"] else None,
                            alternatives=alts,
                            progress=actual[0] - r["x"] if r["answer"] else None,
                            status=r["status"],
                            kind="unsupported"
                            if not r["answer"]
                            else "positive"
                            if actual[1]
                            else "negative",
                            source=["final", g["i"], g["epoch"], j],
                            version="e816cf0",
                            uncertainty="same adapter; alternatives ignore rejection",
                            training_reward=None,
                        )
                    )
    dump("summary", summary)
    (P / "experience.jsonl").write_text(
        "".join(json.dumps(v) + "\n" for v in experience)
    )
    for a, s in summary.items():
        print(
            a,
            *[
                str(s[k][:2]) if s[k] else "-"
                for k in ["first", "online", "novel", "verified"]
            ],
            *[
                round(s[k], 2)
                for k in [
                    "learn",
                    "probes",
                    "steps",
                    "wall_ms",
                    "cpu_ms",
                    "rss",
                    "warm_ms",
                ]
            ],
        )
    print(summary["full"])
    print(
        "direct ms",
        sum(
            sum(c.values())
            for g in logs
            for j, (y, c) in enumerate(g["oracle"])
            if j != 13
        )
        / 1e6,
    )
    print(
        "ledger",
        [
            (
                k,
                len(v),
                *[
                    round(sum(r[f] for r in v) / 1e6, 4)
                    for f in ("probe_ns", "update_ns", "cpu_ns")
                ],
            )
            for k in set(r["kind"] for r in data("ledger"))
            for v in [[r for r in data("ledger") if r["kind"] == k]]
        ],
    )
    print(
        "matched",
        sum(r["first"]["correct"] for r in data("matched")),
        sum(r["prediction_ns"] for r in data("matched")),
        sum(r["init"]["wall"] + r["cold"]["wall"] for r in data("matched")) / 1e6,
        sum(t["hot"]["wall"] for r in data("matched") for t in r["times"]) / 35000,
    )
    print("repeat", [(r["i"], round(r["ratio"], 1)) for r in data("repeat12")])
    print("sustain", data("sustain")[0], data("sustain")[-1])


def agents():
    rows = lines("agents")
    assert len({(r["i"], r["arm"]) for r in rows}) == len(rows) == 504
    results = {}
    for a in "ABCDEFPR":
        v = sorted([r for r in rows if r["arm"] == a], key=lambda r: r["i"])
        if a == "A":
            base = v
        diff = [int(r["ok"]) - int(b["ok"]) for r, b in zip(v, base)]
        rng = random.Random(64)
        boot = sorted(sum(rng.choices(diff, k=63)) / 63 for _ in range(10000))
        k = sum(r["ok"] for r in v)
        s = dict(
            success=ci(k, len(v)),
            wins=diff.count(1),
            loss=diff.count(-1),
            paired=[boot[249], boot[9749]],
            unsupported=sum(r["ok"] and not r["supported"] for r in v),
            blocked=sum(r["blocked"] for r in v),
            explore=sum(len(r["physical"]) for r in v),
            sim=sum(r["simulated"] for r in v),
            wall=sum(r["wall"] for r in v) / 1e9,
            cpu=sum(r["cpu"] / 1e9 + r["server_cpu"] for r in v),
            rss=max(r["rss"] for r in v),
            server=max(r["server_rss"] for r in v),
            choices=dict(Counter(r["choice"] for r in v)),
            **{
                key: sum(r["model"].get(key, 0) for r in v)
                for key in ["calls", "input", "output", "ms"]
            },
        )
        results[a] = s
        print(a, s)
    dump("agent_summary", results)


if __name__ == "__main__":
    bench()
    if (P / "agents.jsonl").exists() and len(lines("agents")) == 504:
        agents()
