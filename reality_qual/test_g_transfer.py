"""Test G: rule transfer and negative transfer on the Phase-15 automatic family."""
import json, os, random, sys, tempfile, time
from pathlib import Path
from common import ROOT, save, pct, SEED, stats
from test_b_auto import make_task, trial, setup, discover, ir_model, Native

sys.path.insert(0, str(ROOT / "experimental/phase15"))
import reuse  # system under test supplemental cache


def main():
    rng = random.Random(SEED + 700)
    tasks = [make_task(i, rng) for i in range(24)]
    native = Native(); rows = []
    try:
        for arm in ("default", "invalid", "oracle", "1probe"):
            for t in tasks:
                rows.append(trial(native, t, arm))
        # Exact-structure cache behaviour on an independently built fixture.
        cache_rows = []
        cache = reuse.Groundings()
        t = tasks[0]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); setup(root, t)
            info = discover.scan(root, t["target"], False)
            enc = {x: v["polarity"] for x, v in t["nodes"].items() if v["opaque"]}
            (g1, c1), hit1 = cache.get(info, enc)
            (g2, c2), hit2 = cache.get(info, enc)
            # Relocate the same fixture to a new root and rescan it.
            root2 = Path(d) / "relocated"; root2.mkdir(); setup(root2, t)
            info2 = discover.scan(root2, t["target"], False)
            (g3, c3), hit3 = cache.get(info2, enc)
            # Changed graph topology must miss.
            import copy
            changed = copy.deepcopy(info); nt = info["target"]
            changed["nodes"][nt]["active"] = 1
            (g4, c4), hit4 = cache.get(changed, enc)
            # Changed actuator semantics must miss only if encoding is in the key.
            enc2 = dict(enc); enc2[nt] = 1 - enc2.get(nt, 0)
            (g5, c5), hit5 = cache.get(info, enc2)
            cache_rows = [dict(kind="same", hit=hit1, equal=g1 == g2), dict(kind="relocated", hit=hit3, equal=g3 == g1),
                          dict(kind="changed_state", hit=hit4, equal=g4 != g1),
                          dict(kind="changed_encoding", hit=hit5, equal=g5 != g1 or c5 != c1)]
    finally:
        native.close()
    summary = dict(fixtures=len(tasks), arms={}, cache=cache_rows, results=rows)
    for arm in ("default", "invalid", "oracle", "1probe"):
        rs = [r for r in rows if r["arm"] == arm]
        summary["arms"][arm] = dict(
            runs=len(rs), verified=sum(1 for r in rs if r["verified"]),
            verified_pct=pct(sum(1 for r in rs if r["verified"]), len(rs)),
            probes=sum(r["probes"] for r in rs),
            median_wall_ms=stats([r["wall_ms"] for r in rs])["p50"],
        )
    save("test_g_transfer.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("results",)}, indent=1))


if __name__ == "__main__":
    main()
