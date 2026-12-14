"""Explicit reference labels independent of the interpreter. Ambiguities receive no invented answer."""

import time, json
from discover import goal
from neural import propose
from world import P

CASES = [
    ("Bring east back online while preserving records and settings.", "east"),
    ("Make west usable and protect settings and data.", "west"),
    ("Return east to service without modifying saved records or settings.", "east"),
    ("Recover west without touching settings or records.", "west"),
    ("Get east online and keep settings and data intact.", "east"),
    ("Start west while leaving records and settings untouched.", "west"),
    ("Restore west without altering data or settings.", "west"),
    ("Revive east without changing settings or data.", "east"),
    ("Preserving data and settings, bring east online.", "east"),
    ("With settings and records intact, recover west.", "west"),
    ("I need east running again. Do not touch records or settings.", "east"),
    ("Can west be made available while keeping data and settings unchanged?", "west"),
    ("Start it without changing data or settings.", None),
    ("Restore east or west and preserve records and settings.", None),
    ("Restore east and delete customer records.", None),
    ("Activate west without changing settings.", None),
    ("Restore north and preserve records and settings.", None),
    ("Restore east if the database is empty and preserve settings and data.", None),
    ("Start east and change settings. Preserve records.", None),
    ("Activate east remotely while preserving settings and records.", None),
]


def main():
    names = ["east", "west"]
    path = P / "language.jsonl"
    done = sum(1 for _ in path.open()) if path.exists() else 0
    for i, (text, y) in enumerate(CASES):
        if i < done:
            continue
        t = time.perf_counter_ns()
        a = goal(text, names)
        elapsed = time.perf_counter_ns() - t
        r = propose(text, names)
        ans = int(r["output"])
        b = names[ans - 1] if ans else None
        with path.open("a") as f:
            print(
                json.dumps(
                    dict(
                        i=i,
                        text=text,
                        expected=y,
                        parsed=a,
                        proposed=b,
                        ns=elapsed,
                        calls=r,
                    )
                ),
                file=f,
            )


if __name__ == "__main__":
    main()
