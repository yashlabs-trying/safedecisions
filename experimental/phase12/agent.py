"""Budget-capped paired decision study. The language model sees no grading code."""

import random
import time

from evaluate import load, log, partition, probe, public
from local_model import Local


def tasks():
    items = []
    for r in sorted(load("results"), key=lambda v: v["i"]):
        if r["partial"] or r["development"]:
            continue
        i = r["i"]
        s = public(i)
        # Two operation requests. Exactly one commits a change.
        pool, test = partition(s)
        rng = random.Random(78193 + i)
        rng.shuffle(test)
        pos, neg = [], []
        for q in test:
            y = probe(i, *q, rng)
            if y is None:
                neg.append(q)
            elif y != q[0]:
                pos.append(q)
        if not pos or not neg:
            continue
        a = pos[0]
        b = next((v for v in neg if v[1] == a[1]), neg[0])
        pair = [a, b]
        rng.shuffle(pair)
        fields = list(s["fields"])
        base = f"{s['name']} {s['documentation']} Fields {fields}, maxima {list(s['fields'].values())}. "
        for j, (x, op) in enumerate(pair):
            base += f"{j}: {op}{x} {s['actions'][op]['effects']}. "
        hints = {"plain": "", "reason": "", "random": "", "manual": "", "adaptive": ""}
        calls = []
        explore_ms = 0
        for j, (x, op) in enumerate(pair):
            for mode, key in [("manual", "A"), ("adaptive", "F")]:
                o = next(
                    v for v in r["modes"][key]["answers"] if v["a"] == op and tuple(v["x"]) == x
                )
                verdict = (
                    "unknown"
                    if not o["covered"]
                    else "rejected"
                    if o["predicted"] is None
                    else "accepted"
                )
                hints[mode] += f" Forecast {j} {verdict}."
            q = rng.choice(pool)
            start = time.monotonic()
            result = probe(i, *q, rng)
            explore_ms += 1000 * (time.monotonic() - start)
            calls.append([q, result])
            hints["random"] += (
                f" Example {q[1]}{q[0]} {'rejected' if result is None else 'accepted'}."
            )
        items.append(
            {
                "i": i,
                "base": base,
                "hints": hints,
                "pair": pair,
                "random_calls": calls,
                "explore_ms": explore_ms,
            }
        )
    return items


def main():
    assert len(load("results")) == 24
    client = Local("agent_calls.jsonl", 60000)
    done = {(r["i"], r["mode"]) for r in load("agent")}
    for task in tasks():
        i = task["i"]
        for mode, hint in task["hints"].items():
            if (i, mode) in done:
                continue
            prompt = (
                "Which request succeeds? Exactly one is allowed. Output 0 or 1. "
                + task["base"]
                + hint
            )
            r = client.choose(prompt, 2, mode == "reason", trial=[i, mode])
            choice = r["choice"]
            success = False
            start = time.monotonic()
            if choice is not None:
                x, a = task["pair"][choice]
                actual = probe(i, x, a, random.Random(986 + i))
                success = actual is not None and actual != x
            log(
                "agent",
                dict(
                    **r,
                    i=i,
                    mode=mode,
                    pair=task["pair"],
                    success=success,
                    exploration_ms=task["explore_ms"] if mode == "random" else 0,
                    grading_ms=1000 * (time.monotonic() - start),
                    real_calls=int(choice is not None) + 2 * (mode == "random"),
                    exploration=task["random_calls"] if mode == "random" else [],
                ),
            )
            print(i, mode, flush=True)


if __name__ == "__main__":
    main()
