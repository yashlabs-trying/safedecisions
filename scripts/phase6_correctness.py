"""Randomized differential correctness test for the native assignment fast path."""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p
import phase5_planner as pp

RAW6 = p.ROOT / "reports/phase6/raw"


def main():
    rng = random.Random(61)
    mismatches = []
    total = 120
    for i in range(total):
        n = rng.randint(3, 9)
        t = p.make_task(f"p6diff_{i}", "resource", n, n, 7000 + i)
        expected = bool(p.plan_labels(t))
        r = pp.run(t, timeout=5)
        got = r["success"]
        if expected != got:
            mismatches.append({"task": t["id"], "expected": expected, "got": got,
                               "termination": r.get("termination"), "plan": r.get("plan")})
        elif got:
            ok, err, _ = p.replay(t, r["plan"])
            if not ok:
                mismatches.append({"task": t["id"], "expected": True, "got": got,
                                   "replay_error": err, "plan": r["plan"]})
    out = {"cases": total, "mismatches": len(mismatches), "rows": mismatches[:20]}
    (RAW6 / "correctness.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({"cases": total, "mismatches": len(mismatches)}, indent=2))


if __name__ == "__main__":
    main()
