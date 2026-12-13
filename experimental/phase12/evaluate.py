"""Trusted grader. Only public descriptors and charged responses cross into discovery."""

import json
import random
import resource
import subprocess
import time
from collections import Counter

from discovery import UNKNOWN, Budget, Learner, Store, facts
from fixtures import partition, probe, public, truth
from language import apply, digest, graph
from local_model import OUT, ROOT
from manual import privileged

LIMITS = [0, 10, 25, 50, 100, 250]


def log(name, row):
    with (OUT / (name + ".jsonl")).open("a") as f:
        print(json.dumps(row, separators=(",", ":")), file=f)


def load(name):
    path = OUT / (name + ".jsonl")
    return list(map(json.loads, path.read_text().splitlines())) if path.exists() else []


def train(i, obj, pool, budget, rng):
    start = time.monotonic()
    cpu = time.process_time()
    durations = []
    while budget.left:
        q = obj.next_query(pool, budget)
        if q is None:
            break
        x, a = q
        budget.charge(a)
        t = time.perf_counter_ns()
        y = probe(i, x, a, rng, obj.s["version"])
        durations.append(time.perf_counter_ns() - t)
        obj.observe(x, a, y)
    return {
        "probes": len(durations),
        "probe_ns": sum(durations),
        "ms": (time.monotonic() - start) * 1000,
        "cpu_ms": (time.process_time() - cpu) * 1000,
    }


def evaluate(i, obj, test, answers, manual=False):
    rows = []
    for (x, a), y in zip(test, answers):
        t = time.perf_counter_ns()
        if manual:
            predicted, status, level = truth(i, x, a), "MANUAL", "F1"
        else:
            predicted, status, level = obj.predict(x, a)
        ns = time.perf_counter_ns() - t
        rows.append(
            {
                "x": x,
                "a": a,
                "expected": y,
                "predicted": predicted,
                "status": status,
                "level": level,
                "covered": predicted != UNKNOWN,
                "correct": predicted == y,
                "failure_ok": predicted != UNKNOWN and (predicted is None) == (y is None),
                "ns": ns,
            }
        )
    return rows


def counts(rows):
    return {
        "n": len(rows),
        "covered": sum(r["covered"] for r in rows),
        "correct": sum(r["correct"] for r in rows),
        "failure_ok": sum(r["failure_ok"] for r in rows),
        "verified": sum(r["status"] == "VERIFIED" for r in rows),
        "verified_wrong": sum(r["status"] == "VERIFIED" and not r["correct"] for r in rows),
        "levels": dict(Counter(r["level"] for r in rows)),
    }


def native(i, obj, manual=False):
    s = obj.s
    selected = {a: obj.rules[a][v[0]] for a, v in obj.live.items() if v}
    if manual:
        selected = privileged(i, s)
    if not selected:
        return {"skipped": "no survivor"}
    pool, test = partition(s)
    states = sorted({x for x, a in pool + test})
    spec = graph(s, selected, states[0])
    if manual and i == 9:
        next(a for a in spec["actions"] if a["name"] == "buy")["pre"].append("v1 > 1 || v2 == 1")
    for k, x in enumerate(states):
        spec["actions"].append(
            {
                "name": f"init{k}",
                "effects": [{"target": f"v{j}", "value": str(n)} for j, n in enumerate(x)],
            }
        )
    start = time.perf_counter()
    result = subprocess.run(
        [ROOT / "target/p12/native"],
        input=json.dumps(
            {"domain": spec, "actions": len(selected), "states": len(states), "repeats": 100}
        ).encode(),
        capture_output=True,
        check=False,
        timeout=40,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode())
    r = json.loads(result.stdout)
    wall = time.perf_counter() - start
    expected = [
        truth(i, x, a) if manual else apply(rule, x, obj.caps)
        for x in states
        for a, rule in selected.items()
    ]
    got = [None if y is None else tuple(y) for y in r.pop("answers")]
    assert got == expected, (i, got[:4], expected[:4])
    return dict(
        **r,
        n=len(got),
        wall=wall,
        rate=len(got) * 100 / r["warm_s"],
        domain_hash=digest(spec),
        grounded=list(selected),
    )


def trajectory(i, obj, mode, test, answers):
    # Only score paths whose every state/action belongs to the untouched partition.
    table = dict(zip(test, answers))
    steps = []
    for (x, a), y in table.items():
        if y is None or x == y:
            continue
        for b in obj.live:
            if (y, b) not in table:
                continue
            z = table[(y, b)]
            first, second = evaluate(i, obj, [(x, a), (y, b)], [y, z], mode == "A")
            steps.append(
                (
                    first["correct"] and second["correct"],
                    first["covered"] and second["covered"],
                    first["status"] == second["status"] == "VERIFIED",
                )
            )
    return {
        "paths": len(steps),
        "path_ok": sum(v[0] for v in steps),
        "path_coverage": sum(v[1] for v in steps),
        "path_verified": sum(v[2] for v in steps),
    }


def main():
    priors = {r["schema"]: r["rules"] for r in load("priors")}
    store = Store(ROOT / "target/p12/knowledge.sqlite")
    done = {r["i"] for r in load("results")}
    start = time.monotonic()
    for i in list(range(0, 24, 4)) + [j for j in range(24) if j % 4]:
        if i in done:
            continue
        if time.monotonic() - start > 7200:
            break
        s = public(i)
        pool, test = partition(s)
        while digest(s) not in priors:
            if time.monotonic() - start > 3600:
                raise TimeoutError("model budget")
            time.sleep(3)
            priors = {r["schema"]: r["rules"] for r in load("priors")}
        proposal = priors[digest(s)]
        prior = {a: r["rule"] for a, r in proposal.items() if r["rule"] is not None}
        assert set(pool).isdisjoint(test)
        t = time.perf_counter_ns()
        answers = [probe(i, x, a, random.Random(12000 + j)) for j, (x, a) in enumerate(test)]
        direct = time.perf_counter_ns() - t
        if not s["partial"]:
            assert answers == [truth(i, x, a) for x, a in test]
        result = {
            "i": i,
            "name": s["name"],
            "development": i % 4 == 0,
            "partial": s["partial"],
            "facts": facts(s),
            "direct_ns": direct,
            "n": len(test),
            "split": digest(test),
            "modes": {},
        }
        for mode in "ABCDEFG":
            t = time.perf_counter_ns()
            obj = (
                store.restore(s)
                if mode == "G"
                else Learner(s, mode, prior if mode in "BF" else None)
            )
            init = time.perf_counter_ns() - t
            rng = random.Random(331)
            curve = []
            spent = 0
            total = Counter()
            for limit in LIMITS:
                if limit and mode in "CDEF":
                    budget = Budget(s["actions"], maximum=limit - spent)
                    extra = train(i, obj, pool, budget, rng)
                    total.update(extra)
                    spent += extra["probes"]
                data = evaluate(i, obj, test, answers, mode == "A")
                curve.append(dict(limit=limit, spent=spent, **counts(data)))
            metrics = dict(
                init_ns=init,
                cost=dict(total),
                curve=curve,
                answers=data,
                **trajectory(i, obj, mode, test, answers),
            )
            if mode in "CDEF":
                metrics["history"] = obj.audit
            if mode == "A" and not s["partial"]:
                metrics["native"] = native(i, obj, True)
            if mode == "F":
                metrics["native"] = native(i, obj) if not s["partial"] else None
                metrics["version"] = store.save(obj)
                metrics["rules"] = obj.snapshot()["rules"]
                if s["partial"]:
                    samples = []
                    for x, a in pool:
                        d = obj.distribution(x, a)
                        if not d["n"]:
                            continue
                        outcomes = [probe(i, x, a, rng) is not None for _ in range(20)]
                        samples.append(dict(x=x, a=a, **d, success=sum(outcomes), n_test=20))
                    metrics["distribution"] = samples
            if mode == "G":
                assert [(r["predicted"], r["status"]) for r in data] == [
                    (r["predicted"], r["status"]) for r in result["modes"]["F"]["answers"]
                ]
            result["modes"][mode] = metrics
        result["rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        log("results", result)
        print(i, s["name"], flush=True)
    s = public(10, 2)
    pool, test = partition(s)
    changed = store.restore(s)
    assert not changed.audit and not changed.checked
    before = counts(evaluate(10, changed, test, [truth(10, x, a, 2) for x, a in test]))
    cost = train(10, changed, pool, Budget(s["actions"]), random.Random(331))
    after = counts(evaluate(10, changed, test, [truth(10, x, a, 2) for x, a in test]))
    store.save(changed)
    (OUT / "drift.json").write_text(
        json.dumps({"before": before, "after": after, "cost": cost, "history": changed.audit})
    )
    store.db.close()


if __name__ == "__main__":
    main()
