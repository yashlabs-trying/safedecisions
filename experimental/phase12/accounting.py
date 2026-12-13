"""Independent calibration, operating costs and empirical scorecard after all runs."""

import json
import math
import random
import statistics as st
import time
from collections import Counter

from evaluate import OUT, ROOT, Store, load, partition, probe, public
from language import digest
from runtime import Runtime


def interval(k, n):
    if not n:
        return None
    z = 1.959964
    p = k / n
    a = p + z * z / (2 * n)
    b = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    c = 1 + z * z / n
    return [round(x, 5) for x in [p, max(0, (a - b) / c), min(1, (a + b) / c)]]


def total(curves):
    rows = []
    for group in zip(*curves):
        s = Counter()
        for r in group:
            s.update({k: v for k, v in r.items() if type(v) == int and k != "limit"})
        rows.append(
            dict(
                s,
                limit=group[0]["limit"],
                accuracy=interval(s["correct"], s["covered"]),
                coverage=interval(s["covered"], s["n"]),
                success=interval(s["correct"], s["n"]),
                precision=interval(s["verified"] - s["verified_wrong"], s["verified"]),
            )
        )
    return rows


def run():
    data = load("results")
    assert sorted(r["i"] for r in data) == list(range(24))
    dev = [r for r in data if r["development"]]
    test = [r for r in data if not r["development"] and not r["partial"]]
    stochastic = [r for r in data if r["partial"]]
    report = {}
    for mode in "ABCDEFG":
        metrics = [r["modes"][mode] for r in test]
        seq = Counter()
        for v in metrics:
            seq.update({k: n for k, n in v.items() if k.startswith("path")})
        report[mode] = {
            "curve": total([m["curve"] for m in metrics]),
            "trajectory": dict(seq),
            "ms": sum(r["cost"].get("ms", 0) for r in metrics),
            "cpu_ms": sum(r["cost"].get("cpu_ms", 0) for r in metrics),
            "init_ms": sum(r["init_ns"] for r in metrics) / 1e6,
        }
    report["no_llm"] = total(
        [r["curve"] for r in load("symbolic") if r["i"] in {x["i"] for x in test}]
    )
    # Status-frequency estimates use only independent development answers.
    cal = {}
    for status in ["VERIFIED", "INFERRED", "CONTRADICTED", "SPECULATIVE"]:
        sample = [
            v
            for r in dev
            for v in r["modes"]["F"]["answers"]
            if v["status"] == status and v["covered"]
        ]
        cal[status] = interval(sum(v["correct"] for v in sample), len(sample))
    answers = [v for r in test for v in r["modes"]["F"]["answers"]]
    scored = [v for v in answers if v["covered"] and cal[v["status"]]]
    report["calibration"] = {
        "bins": cal,
        "n": len(scored),
        "total": len(answers),
        "brier": st.mean((v["correct"] - cal[v["status"]][0]) ** 2 for v in scored)
        if scored
        else None,
        "high_conf_errors": sum(not v["correct"] and cal[v["status"]][0] >= 0.99 for v in scored),
    }
    report["rules"] = {}
    for r in test:
        v = r["modes"]["F"]
        for a in r["facts"]["actions"]:
            aa = [q for q in v["answers"] if q["a"] == a]
            report["rules"][r["name"] + "/" + a] = {
                "n": len(aa),
                "all_correct": bool(aa) and all(q["correct"] for q in aa),
                "conflicts": sum(bool(h["discrepancy"]) for h in v["history"] if h["a"] == a),
            }
    report["probability"] = {}
    for r in stochastic:
        trials = r["modes"]["F"]["distribution"]
        # Each context was observed during acquisition. Scores use independent fresh draws.
        n = sum(t["n_test"] for t in trials)
        brier = (
            sum(
                (1 - t["p_success"]) ** 2 * t["success"]
                + t["p_success"] ** 2 * (t["n_test"] - t["success"])
                for t in trials
            )
            / n
        )
        report["probability"][r["name"]] = {
            "n": n,
            "contexts": len(trials),
            "brier": brier,
            "contradictions": sum(t["contradictory"] for t in trials),
            "unknown": sum(not v["covered"] for v in r["modes"]["F"]["answers"]),
        }
    report["inference"] = {
        key: sum(r[key] for r in load("proposals"))
        for key in ("input", "output", "ms", "calls", "usd")
    }
    report["rss_kib"] = max(r["rss_kib"] for r in data)
    report["native"] = {
        "checked": sum(r["modes"]["F"]["native"].get("n", 0) for r in data if not r["partial"]),
        "median_per_second": st.median(
            r["modes"]["F"]["native"]["rate"] for r in test if "rate" in r["modes"]["F"]["native"]
        ),
    }
    report["costs"] = []
    store = Store(ROOT / "target/p12/knowledge.sqlite")
    confidence = {k: v[0] for k, v in cal.items() if v}
    priors = {v["schema"]: v["rules"] for v in load("priors")}
    for r in test:
        s = public(r["i"])
        t = time.perf_counter_ns()
        obj = store.restore(s, r["modes"]["F"]["version"])
        retrieval = time.perf_counter_ns() - t
        assert len(obj.audit) == len(r["modes"]["F"]["history"])
        t = time.perf_counter_ns()
        rt = Runtime(obj, confidence)
        setup = time.perf_counter_ns() - t
        test_queries = partition(s)[1]
        hits = 0
        levels = Counter()
        durations = []
        for rep in range(11):
            t = time.perf_counter_ns()
            for q, v in zip(test_queries, r["modes"]["F"]["answers"], strict=True):
                y = rt.query(*q)
                levels[y["level"]] += 1
                if y["status"] == "VERIFIED":
                    hits += 1
                    assert v["status"] == "VERIFIED"
                    pred = y["predicted"]
                    assert (list(pred) if pred is not None else None) == v["predicted"]
            durations.append(time.perf_counter_ns() - t)
        n = len(test_queries)
        direct = []
        for rep in range(3):
            rng = random.Random(rep)
            t = time.perf_counter_ns()
            for q in test_queries:
                probe(r["i"], *q, rng)
            direct.append(time.perf_counter_ns() - t)
        prior_ms = sum(v["ms"] for v in priors[digest(s)].values())
        avoided = hits / (11 * n)
        direct_ns = st.median(direct) / n
        sim_ns = st.median(durations[1:]) / n
        saving = direct_ns * avoided - sim_ns
        learned = (
            (r["modes"]["F"]["cost"]["ms"] + prior_ms) * 1e6 + setup + r["modes"]["F"]["init_ns"]
        )
        report["costs"].append(
            {
                "name": s["name"],
                "direct_ns": direct_ns,
                "sim_ns": sim_ns,
                "discovery_ms": learned / 1e6,
                "retrieval_ms": retrieval / 1e6,
                "setup_ms": setup / 1e6,
                "levels": dict(levels),
                "verified_share": avoided,
                "n": n,
                "break_even": math.ceil(learned / saving) if saving > 0 else None,
            }
        )
        store.save(obj, confidence)
    store.db.close()
    (OUT / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    run()
