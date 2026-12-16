"""Recount the benchmark and check per-mode trace hashes against the frozen run."""
import json
from pathlib import Path
import sys

from .run import HERE, CONFIGS, digest, summarize, worlds


def fingerprint(rows):
    by_arm = {}
    for arm in CONFIGS:
        by_arm[arm] = digest(sorted(
            (r["id"], r["edge_hash"], r["prediction_hash"], r["status"])
            for r in rows if r["arm"] == arm
        ))
    return by_arm


def check(folder):
    summary = json.loads((folder / "summary.json").read_text())
    if summary != json.loads((HERE / "expected.json").read_text()):
        raise ValueError("summary changed, inspect timeouts and per-mode scores")
    rows = [json.loads(line) for line in (folder / "records.jsonl").read_text().splitlines()]
    fresh = json.loads((folder / "fresh.json").read_text())
    if fresh != worlds.generate(summary["seed"]):
        raise ValueError("fresh manifest changed")
    expected = {(w["id"], arm) for w in worlds.read(HERE / "fixed.json") + fresh
                for arm in CONFIGS}
    if len(rows) != len(expected) or {(r["id"], r["arm"]) for r in rows} != expected:
        raise ValueError("incomplete or duplicated matrix")
    if summarize(rows) != summary["results"] or len(rows) != summary["runs"]:
        raise ValueError("scores changed")
    if fingerprint(rows) != json.loads((HERE / "traces.json").read_text()):
        raise ValueError("action trace, prediction or status changed")
    print("Verified", len(rows), "world-method results")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
