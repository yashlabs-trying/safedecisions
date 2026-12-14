"""Supplementary structural reuse and transfer diagnostics after policy freeze."""

import time, json, tempfile, resource, copy, statistics
from collections import OrderedDict
from pathlib import Path
from discover import scan
from model import Native, lower
from world import P, setup, execute, grade


class Groundings:
    """Never cache observation authority. The caller supplies freshly validated facts."""

    def __init__(self):
        self.entries = OrderedDict()

    def get(self, info, encoding):
        key = (
            1,
            info["target"],
            tuple(
                (
                    x,
                    v["kind"],
                    v["active"],
                    tuple(v["needs"]),
                    v["opaque"],
                    encoding.get(x, 0),
                )
                for x, v in info["nodes"].items()
            ),
        )
        hit = key in self.entries
        if not hit:
            if len(self.entries) >= 16:
                self.entries.popitem(last=False)
            self.entries[key] = lower(info, encoding)
        return self.entries[key], hit


def test():
    records = []
    cache = Groundings()
    tasks = json.loads((P / "manifest.json").read_text())
    trials = [
        v
        for v in map(json.loads, (P / "final.jsonl").read_text().splitlines())
        if v["arm"] == "F" and v["graph"]
    ]
    assert len(trials) > 0
    native = Native()
    for r in trials:
        t = tasks[r["id"]]
        info = r["info"]
        enc = {x: q["polarity"] for x, q in r["claims"].items()}
        (model, ops), _ = cache.get(info, enc)
        assert model == r["graph"]
        # Canonical shape is independent of external identity. Concrete commands are not.
        cold = native.solve(model)
        warm = native.solve(model)
        assert warm["hit"] and cold["path"] == warm["path"]
        durations = {}
        for k in ("rebuild", "reuse"):
            ts = time.perf_counter_ns()
            for _ in range(200):
                if k == "reuse":
                    (graph, cmd), hit = cache.get(info, enc)
                    assert hit
                else:
                    graph, cmd = lower(info, enc)
            durations[k] = (time.perf_counter_ns() - ts) / 200
            assert graph == model and cmd == ops
        changed = copy.deepcopy(info)
        changed["nodes"][info["target"]]["active"] = 1
        (other, _), hit = cache.get(changed, enc)
        assert other != model and not hit
        # Separate disposable layout, fresh scan and actuator. Rebind only equivalent contracts.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "relocated"
            root.mkdir()
            setup(root, t)
            current = scan(root, info["target"])
            (again, bound), hit = cache.get(current, enc)
            assert again == model
            path = [bound[i] for i in warm["path"]]
            trace = execute(root, t, path)
            ok = grade(root, t, trace)["ok"]
            assert ok
        records.append(
            dict(
                id=r["id"],
                cold=cold,
                warm=warm,
                transfer=ok,
                cache_entries=len(cache.entries),
                **durations,
            )
        )
    native.close()
    (P / "reuse.json").write_text(json.dumps(records, indent=1) + "\n")
    print(
        "grounding ns",
        *[statistics.median(r[k] for r in records) for k in ("rebuild", "reuse")],
    )
    misses = [v for v in records if not v["cold"]["hit"]]
    print(
        "compile/cache ns",
        len(misses),
        *[
            statistics.median(r[k]["build_ns"] for r in misses)
            for k in ("cold", "warm")
        ],
    )
    # Repeat requests without adding new storage. Include only measured timing blocks.
    native = Native()
    blocks = []
    for j in range(10):
        ts = time.perf_counter_ns()
        for i in range(500):
            a = native.solve(trials[i % len(trials)]["graph"])
            assert a["entries"] <= 16
        pid = native.proc.pid
        blocks.append(
            dict(
                n=j,
                wall=time.perf_counter_ns() - ts,
                entries=a["entries"],
                python=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                native=int(
                    Path(f"/proc/{pid}/status")
                    .read_text()
                    .split("VmHWM:")[1]
                    .split()[0]
                ),
            )
        )
    native.close()
    (P / "sustain.json").write_text(json.dumps(blocks, indent=1) + "\n")


if __name__ == "__main__":
    test()
