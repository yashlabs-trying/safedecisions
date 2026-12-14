"""Archive verifier without imports from model, compiler, runtime or fixtures."""

import math, json, hashlib, random, re, statistics
from pathlib import Path
from collections import Counter

P = Path("reports/phase15/raw")


def load(n):
    return json.loads((P / (n + ".json")).read_text())


def rows(n):
    return list(map(json.loads, (P / (n + ".jsonl")).read_text().splitlines()))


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
            round(x * 100, 3)
            for x in (p, (p + z * z / 2 / n - e) / d, (p + z * z / 2 / n + e) / d)
        ],
    ]


def measure(v):
    n = len(v)
    k = sum(r["verdict"]["ok"] for r in v)
    inf = [r["inference"] for r in v if r["inference"]]
    sol = [r["solver"] for r in v if r["solver"]]
    clocks = Counter()
    for r in v:
        clocks.update(r["times"])
    wall = sum(r["wall"] for r in v) / 1e9
    cpu = sum(r["cpu"] for r in v)
    return dict(
        success=ci(k, n),
        first=ci(sum(bool(r["trace"] and r["trace"][0][2]) for r in v), n),
        withheld=sum(not r["plan"] for r in v),
        preserved=ci(sum(r["verdict"]["safe"] for r in v), n),
        probes=sum(len(r["physical"]) for r in v),
        executed=sum(len(r["trace"]) for r in v),
        generated=sum(s["generated"] for s in sol),
        expanded=sum(s["expanded"] for s in sol),
        ir_bytes=sum(s["ir_bytes"] for s in sol),
        hit=sum(s["hit"] for s in sol),
        build_ms=sum(s["build_ns"] for s in sol) / 1e6,
        search_ms=sum(s["search_ns"] for s in sol) / 1e6,
        verify_ms=sum(s["verify_ns"] for s in sol) / 1e6,
        wall=wall,
        cpu=cpu,
        rss=max(r["rss"] for r in v),
        wall_per=wall / k if k else None,
        cpu_per=cpu / k if k else None,
        calls=len(inf),
        tokens=sum(r["input_tokens"] + r["output_tokens"] for r in inf),
        inference=sum(r["wall"] for r in inf) / 1e9,
        ms={key: val / 1e6 for key, val in clocks.items()},
        accuracy=ci(
            sum(sum(q["fidelity"]) for q in v), sum(len(q["fidelity"]) for q in v)
        ),
    )


def check():
    for f, h in load("baseline_hashes").items():
        assert hashlib.sha256(Path(f).read_bytes()).hexdigest() == h, f
    assert (
        sum(
            map(
                int,
                re.findall(r"ok\. (\d+) passed", (P / "core/tests.txt").read_text()),
            )
        )
        == 68
    )
    assert len(rows("kernel")) == 750
    for n, f in [(10, "tests"), (7, "tests13")]:
        s = (P / (f + ".txt")).read_text()
        assert "OK" in s and f"Ran {n} tests" in s
    assert "Checks passed" in (P / "tests14.txt").read_text()
    trans = [
        q for r in rows("core/transitions") for q in r["rows"] if not q.get("negative")
    ]
    assert len(trans) == 1299 and not any(q["mismatch"] for q in trans)
    assert (
        load("core/assignment_fidelity")["cases"] == 10000
        and load("core/assignment_fidelity")["historical_disagreement"] == 0
    )
    assert (
        len(load("paired")) == 24
        and len({tuple(r["digests"]) for r in load("paired")}) == 1
    )
    assert len(rows("baseline")) == 183
    for a in ("P", "F", "G"):
        assert sum(r["ok"] for r in rows("baseline") if r["arm"] == a) == (
            63 if a == "P" else 48
        )
    t = load("manifest")
    assert Counter(q["split"] for q in t) == dict(dev=40, diag=20, final=60)
    assert all(q["id"] == i for i, q in enumerate(t))
    ids = [q["id"] for q in t if q["split"] == "final"]
    data = rows("final") + rows("models")
    assert len({(r["arm"], r["id"]) for r in data}) == len(data) == 600
    arms = {
        a: sorted((r for r in data if r["arm"] == a), key=lambda v: v["id"])
        for a in sorted(set(r["arm"] for r in data))
    }
    summary = {}
    for a, v in arms.items():
        assert [q["id"] for q in v] == ids
        stats = measure(v)
        stats["categories"] = [
            measure([r for r in v if r["category"] == i])["success"]
            for i in range(1, 7)
        ]
        stats["novel"] = measure([r for r in v if r["category"] in (2, 3, 5)])[
            "success"
        ]
        stats["domains"] = {
            d: measure([r for r in v if t[r["id"]]["domain"] == d])["success"]
            for d in set(x["domain"] for x in t)
        }
        summary[a] = stats
        print(
            a,
            stats["success"][0],
            [c[0] for c in stats["categories"]],
            *[
                round(stats[k], 4)
                for k in (
                    "probes",
                    "executed",
                    "wall",
                    "cpu",
                    "tokens",
                    "rss",
                    "ir_bytes",
                    "generated",
                    "expanded",
                    "hit",
                )
            ],
        )
    for a in ("F", "B", "E", "G", "real"):
        print(a, {k: round(v, 4) for k, v in summary[a].items() if type(v) == float})
    print("stages", summary["F"]["ms"])
    metrics = Counter()
    experiences = []
    for r, b, e in zip(arms["F"], arms["B"], arms["E"]):
        task = t[r["id"]]
        expected = task["target"] if task["eligible"] else None
        names = sorted(task["nodes"])
        guess = int(e["inference"]["output"])
        if (names[guess - 1] if guess else None) == expected:
            metrics["q_sem"] += 1
        if not task["eligible"]:
            assert r["intent"] is None and not r["trace"]
            continue
        assert r["intent"]["entity"] == expected
        nodes = r["info"]["nodes"]
        assert set(nodes) == set(task["required"])
        state = {x: v["active"] for x, v in nodes.items()}
        labels = list(nodes)
        assert r["verdict"]["ok"] and r["verdict"]["safe"]
        assert len(r["trace"]) == sum(not i for i in state.values())
        for i, (x, v) in enumerate(nodes.items()):
            ref = task["nodes"][x]
            for f in ("kind", "active", "opaque"):
                assert v[f] == ref[f]
            assert sorted(ref["needs"]) == v["needs"]
            metrics["nodes"] += 1
            metrics["edges"] += len(v["needs"])
            guards = r["graph"]["actions"][i]["pre"]
            assert sorted(guards) == sorted(
                [f"v{i} == 0"] + [f"v{labels.index(y)} == 1" for y in ref["needs"]]
            )
            assert r["graph"]["actions"][i]["effects"] == [
                dict(target="v" + str(i), value="1")
            ]
        for j, (x, arg, y) in enumerate(r["trace"]):
            ref = task["nodes"][x]
            assert not state[x] and all(state[d] for d in ref["needs"])
            assert y == 1 == arg ^ ref["polarity"]
            state[x] = y
            assert list(state.values()) == r["solver"]["states"][j + 1]
        assert all(state.values())
        avail = [
            x
            for x, v in nodes.items()
            if not v["active"] and all(nodes[q]["active"] for q in v["needs"])
        ]
        experiences.append(
            dict(
                id=r["id"],
                request=task["objective"],
                intent=r["intent"],
                initial=nodes,
                model_proposal=b["plan"],
                accepted_trace=r["trace"],
                type="independently observed outcome",
                value_type="exact minimum in finite IR",
                cost=len(r["trace"]),
                alternatives=[
                    dict(entity=x, cost=1, status="unverified simulated hypothesis")
                    for x in avail
                ],
                correction=r["claims"],
                assumption="binary controls are empirical, no bounded incumbent used",
                source=["final", "F", r["id"]],
                failure=None if b["verdict"]["ok"] else "unassisted incomplete",
                reward=None,
            )
        )
    effects = rows("effects")
    assert len(effects) == 54
    for e in effects:
        for q in e["checks"]:
            assert q["safe"]
            metrics[q["mode"]] += int(q["observed"] == q["expected"])
            metrics[q["mode"] + "_n"] += 1
        for v in e["transfer"]:
            assert v["validated"] == 1 and v["old_result"] == int(not v["flip"])
            metrics["flipped" if v["flip"] else "equivalent"] += 1
    print(metrics)
    for g in ("prior", "confirmed"):
        print(g, ci(metrics[g], metrics[g + "_n"]))
    assert len(load("reuse")) == 54 and all(r["transfer"] for r in load("reuse"))
    assert all(r["entries"] <= 16 for r in load("sustain"))
    delta = [
        sum(
            int(x["verdict"]["ok"]) - int(b["verdict"]["ok"])
            for x, b in zip(arms["F"], arms["B"])
            if x["id"] % 10 == j
        )
        for j in range(10)
    ]
    rng = random.Random(901)
    draws = sorted(sum(rng.choices(delta, k=10)) / 60 for _ in range(10000))
    print("delta", draws[249], draws[9749])
    print(
        "kernel",
        [
            statistics.median(
                r["adaptive_us"]
                for r in rows("kernel")
                if r["n"] == 100000 and r["mode"] == mode and r["k"] == k
            )
            for mode, k in [("local", 1), ("fan", 100000)]
        ],
    )
    print("unknown semantics", sum(len(r["claims"]) for r in arms["F"]))
    print(
        "E proposals",
        Counter(
            (bool(int(r["inference"]["output"])), t[r["id"]]["eligible"])
            for r in arms["E"]
        ),
    )
    lang = rows("language")
    assert len(lang) == 20
    print(
        "semantic ms",
        sum(r["ns"] for r in lang) / 1e6,
        sum(r["calls"]["wall"] for r in lang) / 1e6,
        sum(r["calls"]["input_tokens"] + r["calls"]["output_tokens"] for r in lang),
    )
    (P / "experience.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in experiences)
    )
    (P / "summary.json").write_text(
        json.dumps(
            dict(arms=summary, metrics=metrics, delta95=[draws[249], draws[9749]]),
            indent=1,
        )
        + "\n"
    )
    print("Verified archive.")


if __name__ == "__main__":
    check()
