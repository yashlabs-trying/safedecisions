"""Pin worker affinity, counterbalance order, and compare identical disabled paths."""

import os, subprocess, json, statistics, random, hashlib
from pathlib import Path

P = Path("reports/phase15/raw")
bin = Path("target/p11/F-sustain11")
cpus = sorted(os.sched_getaffinity(0))
os.sched_setaffinity(0, {cpus[0]})
results = []
for j in range(12):
    for label in ["off", "control"] if j % 2 else ["control", "off"]:
        lines = subprocess.check_output([str(bin), "1"], timeout=120).splitlines()
        row = json.loads(lines[-1])
        assert row["episodes"] == 1000000
        results.append(
            dict(
                pair=j,
                label=label,
                cpu=cpus[0],
                sha256=hashlib.sha256(bin.read_bytes()).hexdigest(),
                **row,
            )
        )
        (P / "paired.json").write_text(json.dumps(results, indent=1) + "\n")
assert len(set(tuple(r["digests"]) for r in results)) == 1
ratios = [
    next(r["elapsed_s"] for r in results if r["pair"] == i and r["label"] == "control")
    / next(r["elapsed_s"] for r in results if r["pair"] == i and r["label"] == "off")
    for i in range(12)
]
rng = random.Random(155)
draws = sorted(
    statistics.geometric_mean(rng.choices(ratios, k=12)) for _ in range(10000)
)
print(statistics.geometric_mean(ratios), draws[249], draws[9749], ratios)
