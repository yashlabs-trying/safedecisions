"""SD500 and independently seeded stress tests. Reference state stays in the evaluator."""
import argparse
import hashlib
import json
import multiprocessing as mp
import signal
from collections import Counter, defaultdict
from pathlib import Path

from phase17.interaction import GenericEnvironment
from phase27.discovery import construct_phase27
from . import worlds

HERE = Path(__file__).resolve().parent
LABELS = ("a", "b", "c", "d")
CONFIGS = {
    "active": {"strict": False},
    "strict": {"strict": True},
    "passive": {"strict": False, "active": False},
    "finite": {"family": "finite", "active": False},
}


class Deadline(BaseException):
    pass


def alarm(*args):
    raise Deadline


class BlackBox(GenericEnvironment):
    def __init__(self, world):
        self.world = world
        self.nodes = [tuple(world["init"])]
        self.edges = []
        self.closed = False

    def labels(self):
        return LABELS

    def initial(self):
        return (0,)

    def observe_state(self, token):
        return (self.nodes[token[0]][0],)

    def try_step(self, token, label):
        if self.closed or len(self.edges) >= 100:
            raise RuntimeError("invalid test access or query budget exceeded")
        action = LABELS.index(label)
        state = worlds.tick(self.world, self.nodes[token[0]], action)
        self.nodes.append(state)
        self.edges.append([token[0], action, state[0]])
        return (len(self.edges),), True


def digest(value):
    return hashlib.sha256(worlds.enc(value).encode()).hexdigest()


def evaluate(job):
    w, arm = job
    box = BlackBox(w)
    row = dict(id=w["id"], family=w["family"], level=w["level"], arm=arm)
    predictions = [[], []]
    signal.signal(signal.SIGPROF, alarm)
    signal.setitimer(signal.ITIMER_PROF, 1.0)
    try:
        result = construct_phase27(box, "opaque", **CONFIGS[arm])
        box.closed = True
        row.update(status=result.status, reason=result.reason, metrics=result.metrics)
        if len(result.evidence.records) != len(box.edges):
            raise AssertionError("evidence count mismatch")
        for i, seq in enumerate(worlds.tapes(w)):
            predictions[i] = list(result.rollout(LABELS[u] for u in seq))
    except Deadline:
        row["status"] = "TIMEOUT"
    finally:
        signal.setitimer(signal.ITIMER_PROF, 0)
    row["actions"] = len(box.edges)
    row["edge_hash"] = digest(box.edges)
    row["prediction_hash"] = digest([p + [None] * (1000 - len(p)) for p in predictions])
    truth = [worlds.trace(w, seq) for seq in worlds.tapes(w)]
    for h in (80, 1000):
        answered = sum(len(p[:h]) for p in predictions)
        wrong = sum(a != b for p, y in zip(predictions, truth) for a, b in zip(p[:h], y))
        exact = all(p[:h] == y[:h] for p, y in zip(predictions, truth))
        if exact != (answered == 2*h and not wrong):
            raise AssertionError("inconsistent score")
        row[str(h)] = dict(exact=int(exact and row["status"] != "TIMEOUT"),
                           answered=answered, wrong=wrong)
    return row


def summarize(rows):
    grouped = defaultdict(list)
    for r in rows:
        group = {6: "register", 7: "changed", 8: "small_fsm"}.get(r["level"], "sd500")
        grouped[group, r["arm"]].append(r)
    totals = {}
    for (group, arm), records in sorted(grouped.items()):
        data = dict(n=len(records), statuses=dict(Counter(r["status"] for r in records)),
                    max_actions=max(r["actions"] for r in records))
        for h in ("80", "1000"):
            data[h] = {field: sum(r[h][field] for r in records)
                       for field in ("exact", "wrong", "answered")}
        totals.setdefault(group, {})[arm] = data
    return totals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--seed", default=(HERE / "seed.txt").read_text().strip())
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    fixed = worlds.read(HERE / "fixed.json")
    if digest(fixed) != (HERE / "fixed.sha256").read_text().strip():
        raise ValueError("unexpected SD500 manifest")
    fresh = worlds.generate(args.seed)
    (args.out / "fresh.json").write_text(worlds.enc(fresh))
    jobs = [(w, arm) for w in fixed + fresh for arm in CONFIGS]
    with mp.get_context("fork").Pool(args.jobs, maxtasksperchild=100) as pool:
        with (args.out / "records.jsonl").open("w") as f:
            records = []
            for row in pool.imap(evaluate, jobs, chunksize=2):
                records.append(row)
                f.write(worlds.enc(row) + "\n")
    if len({(r["id"], r["arm"]) for r in records}) != len(jobs):
        raise AssertionError("duplicate or missing cases")
    summary = dict(seed=args.seed, runs=len(jobs), results=summarize(records))
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    for group, arms in summary["results"].items():
        for name, r in arms.items():
            print(group, name, r["80"]["exact"], r["1000"]["exact"], r["statuses"])


if __name__ == "__main__":
    main()
