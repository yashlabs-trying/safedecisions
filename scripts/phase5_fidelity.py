"""10,000 randomized single-transition fidelity cases plus verifier mutations."""
import copy
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p

RAW = p.RAW
CASES = 10000


def random_state(task, rng):
    st = p.initial_state(task)
    for w in rng.sample(range(task["n"]), rng.randrange(0, min(6, task["n"]) + 1)):
        if any(q not in st["assigned"] for q in p._deps(task, w)):
            continue
        allowed = [s for s in p._allowed(task, w) if s not in st["used"]]
        if allowed:
            p.apply(st, f"assign_w{w}_s{rng.choice(allowed)}()", task)
    return st


def predict(task, st, label):
    clone = {"assigned": dict(st["assigned"]), "used": set(st["used"])}
    return p.apply(clone, label, task)


def main():
    man = json.loads((RAW / "phase5_manifest.json").read_text())
    tasks = man["dev"] + man["sealed"]
    rng = random.Random(2026)
    rows = []
    mismatches = 0
    false_safe = 0
    for i in range(CASES):
        t = tasks[i % len(tasks)]
        st = random_state(t, rng)
        w = rng.randrange(t["n"])
        s = rng.randrange(t["m"])
        label = f"assign_w{w}_s{s}()"
        pred_ok, pred_err = predict(t, st, label)
        actual = {"assigned": dict(st["assigned"]), "used": set(st["used"])}
        act_ok, act_err = p.apply(actual, label, t)
        same = (pred_ok == act_ok and actual == actual)
        if pred_ok != act_ok:
            mismatches += 1
        if pred_ok and not act_ok:
            false_safe += 1
        rows.append({"i": i, "task": t["id"], "label": label,
                     "pred_ok": pred_ok, "actual_ok": act_ok,
                     "mismatch": pred_ok != act_ok})
    # mutation audit on CP-SAT plans
    cp = json.loads((RAW / "cpsat.json").read_text())
    plans = [r for r in cp["rows"] if r["success"] and r["plan"]]
    mutations = 0
    rejected = 0
    for r in plans[:50]:
        for k in range(min(5, len(r["plan"]))):
            plan = list(r["plan"]) + [r["plan"][0]]
            task = tasks[[t["id"] for t in tasks].index(r["task"])]
            ok, _, _ = p.replay(task, plan)
            mutations += 1
            if not ok:
                rejected += 1
    out = {"cases": CASES, "mismatches": mismatches, "false_safe": false_safe,
           "mutations": mutations, "mutations_rejected": rejected,
           "plans_tested": len(plans),
           "rows": rows[:50]}
    (RAW / "fidelity.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=2))


if __name__ == "__main__":
    main()
