"""Warm, confirmed cells only. Timed after inference has stopped."""

import json
import random
import resource
import statistics
import time

from evaluate import OUT, ROOT, Store, partition, probe, public
from interface import Episode, verified_reward
from runtime import Runtime


def run():
    s = Store(ROOT / "target/p12/v2.sqlite")
    rows = []
    evidence = []
    for result in json.loads((OUT / "posthoc.json").read_text()):
        i = result["i"]
        schema = public(i)
        queries = partition(schema)[1]
        rng = random.Random(1006 + i)
        t = time.perf_counter_ns()
        m = s.restore(schema)
        restored = time.perf_counter_ns() - t
        rt = Runtime(m)
        first = time.perf_counter_ns() - t
        assert all(q in rt.table for q in queries)
        durations = []
        for rep in range(5):
            row = {}
            for method in ("direct", "sim")[:: 1 if rep % 2 == 0 else -1]:
                reps = 20 if method == "sim" else 1
                start = time.perf_counter_ns()
                cpu = time.process_time_ns()
                for _ in range(reps):
                    if method == "direct":
                        real = [probe(i, *q, rng) for q in queries]
                    else:
                        simulated = [rt.query(*q)["predicted"] for q in queries]
                row[method + "_cpu_ns"] = (time.process_time_ns() - cpu) / (reps * len(queries))
                row[method + "_ns"] = (time.perf_counter_ns() - start) / (reps * len(queries))
            assert real == simulated
            durations.append(row)
        for q, y in zip(queries, real):
            if y is None or y == q[0]:
                continue
            x, a = q
            ep = Episode(m, x, dict(zip(schema["fields"], y)), rt)
            child = ep.fork()
            prediction = child.step(a)
            assert ep.observe() == x and child.export()[0]["training_reward"] is None
            evidence.append(verified_reward(prediction, y, lambda actual, target=y: actual == target))
            break
        direct = statistics.median(v["direct_ns"] for v in durations)
        sim = statistics.median(v["sim_ns"] for v in durations)
        fixed = result["training"]["ms"] + result["audit_ms"] + first / 1e6
        rows.append(
            {
                "i": i,
                "name": schema["name"],
                "n": len(queries),
                "durations": durations,
                "direct_ns": direct,
                "sim_ns": sim,
                "ratio": direct / sim,
                "prior_probes": result["training"]["probes"],
                "confirm_calls": result["confirm_calls"],
                "levels": dict(rt.levels),
                "restore_ms": restored / 1e6,
                "fixed_ms": fixed,
                "break_even": fixed * 1e6 / (direct - sim) if direct > sim else None,
                "rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            }
        )
    s.db.close()
    (OUT / "repeat_cost.json").write_text(json.dumps(rows, indent=2) + "\n")
    (OUT / "experience.jsonl").write_text("".join(json.dumps(r) + "\n" for r in evidence))


if __name__ == "__main__":
    run()
