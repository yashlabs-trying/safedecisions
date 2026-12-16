"""Frozen synthetic qualification. Run as python -m phase28.bench.run."""
import argparse
from collections import Counter, defaultdict
import json
import multiprocessing as mp
from pathlib import Path
import time

from phase27.bench.run import BlackBox, LABELS, digest
from phase27.committee import search as original_search
from phase27.discovery import construct_phase27
from phase27.tree import Tree
from phase28.discovery import construct_phase28
from . import worlds
from .oracle import check_pool

ARMS = ("P27", "Replay", "Active", "Strict")


class Sandbox(BlackBox):
    def try_step(self, token, label):
        if self.closed or len(self.edges) >= 100:
            raise RuntimeError("test-time access or query budget exceeded")
        action = LABELS.index(label)
        z = worlds.tick(self.world, self.nodes[token[0]], action)
        self.nodes.append(z)
        self.edges.append([token[0], action, z[0]])
        return (len(self.edges),), True


def replay_original(initial, edges):
    recorded = iter(edges)

    def query(parent, action):
        p, a, output = next(recorded)
        if p != parent or a != action:
            raise ValueError("baseline probes changed")
        return output

    candidates = original_search(Tree(initial, query, 100), "mixed", True)
    if next(recorded, None) is not None:
        raise ValueError("unused baseline evidence")
    return tuple(m[2] for m in candidates)


def run_one(world, arm, tapes, truth):
    sandbox = Sandbox(world)
    start = time.process_time()
    if arm == "P27":
        result = construct_phase27(sandbox, "opaque", strict=False)
    else:
        mode = "active" if arm == "Active" else "replay"
        result = construct_phase28(sandbox, "opaque", mode=mode, strict=arm == "Strict")
    sandbox.closed = True
    outputs = [list(result.rollout(LABELS[a] for a in tape)) for tape in tapes]
    cpu = time.process_time() - start
    edges = sandbox.edges
    if len(edges) != 100 or len(result.evidence.records) != len(edges):
        raise ValueError("incorrect evidence count")
    row = dict(id=world["id"], family=world["family"], level=world["level"], arm=arm,
               status=result.status, reason=result.reason, cpu=cpu, actions=len(edges),
               edges=digest(edges), predictions=digest(outputs))
    for h in (80, 1000):
        answered = sum(len(p[:h]) for p in outputs)
        wrong = sum(a != b for p, y in zip(outputs, truth) for a, b in zip(p[:h], y))
        exact = all(p[:h] == y[:h] for p, y in zip(outputs, truth))
        row[str(h)] = dict(exact=int(exact), answered=answered, wrong=wrong)
    # Strict mode may return a prefix only. The other arms rank complete programs.
    if arm != "Strict":
        descs = replay_original(world["init"][0], edges) if arm == "P27" else result.candidates
        rank = check_pool(world, descs, edges, tapes, outputs)
        row.update(rank=rank, pool=digest(descs), size=len(descs))
    return row


def job(pair):
    suite, w = pair
    tapes = worlds.W.tapes(w)
    truth = [worlds.trace(w, seq) for seq in tapes]
    rows = [run_one(w, arm, tapes, truth) for arm in ARMS]
    if len({r["edges"] for r in rows if r["arm"] != "Active"}) != 1:
        raise ValueError("Replay changed the original experiment schedule")
    for row in rows:
        row["suite"] = suite
    return rows


def summarize(rows):
    groups = defaultdict(list)
    names = {6: "counters", 7: "changed", 8: "fsm", 9: "composed", 10: "novel"}
    for row in rows:
        name = names.get(row["level"], row["suite"])
        groups[name, row["arm"]].append(row)
    summary = {}
    for (group, arm), items in sorted(groups.items()):
        record = dict(n=len(items), status=dict(Counter(r["status"] for r in items)))
        for h in ("80", "1000"):
            record[h] = {k: sum(r[h][k] for r in items) for k in ("exact", "answered", "wrong")}
        if arm != "Strict":
            record.update(available=sum(r["rank"] > 0 for r in items),
                          selected=sum(r["rank"] == 1 for r in items))
        record["digest"] = digest([{k: v for k, v in row.items() if k != "cpu"} for row in items])
        summary.setdefault(group, {})[arm] = record
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    suites = worlds.suites()
    work = [(suite, world) for suite, cases in suites.items() for world in cases]
    if len({w["id"] for _, w in work}) != 1440:
        raise ValueError("invalid manifest")
    records = []
    with mp.get_context("fork").Pool(args.jobs, maxtasksperchild=50) as pool:
        with (args.out / "records.jsonl").open("w") as f:
            for rows in pool.imap(job, work):
                for row in rows:
                    records.append(row)
                    f.write(json.dumps(row) + "\n")
    summary = summarize(records)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    for family, arms in summary.items():
        print(family, {a: (r["80"]["exact"], r["1000"]["exact"]) for a, r in arms.items()})
    if args.check and summary != json.loads(Path(__file__).with_name("expected.json").read_text()):
        raise ValueError("qualification results or traces changed")


if __name__ == "__main__":
    main()
