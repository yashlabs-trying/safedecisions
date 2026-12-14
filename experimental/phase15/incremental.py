"""Secondary post-freeze measurement. Reuse only the unchanged structure after a fresh observation."""

from pathlib import Path
import json, tempfile, time
from world import P, setup, execute
from discover import scan
from model import lower


def signature(info, enc):
    return (
        1,
        info["target"],
        tuple(
            (x, v["kind"], tuple(v["needs"]), v["opaque"], enc.get(x, 0))
            for x, v in info["nodes"].items()
        ),
    )


def update(previous, compiled, current, enc):
    if signature(current, enc) != previous:
        return lower(current, enc)
    graph, ops = compiled
    variables = [
        var if var["default"] == v["active"] else {**var, "default": v["active"]}
        for var, v in zip(graph["variables"], current["nodes"].values())
    ]
    return {**graph, "variables": variables}, ops


def main():
    tasks = json.loads((P / "manifest.json").read_text())
    result = []
    for row in map(json.loads, (P / "final.jsonl").read_text().splitlines()):
        if row["arm"] != "F" or not row["plan"]:
            continue
        t = tasks[row["id"]]
        enc = {x: r["polarity"] for x, r in row["claims"].items()}
        sig = signature(row["info"], enc)
        saved = lower(row["info"], enc)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            setup(root, t)
            assert execute(root, t, row["plan"][:1])[0][2] == 1
            ts = time.perf_counter_ns()
            now = scan(root, t["target"])
            read = time.perf_counter_ns() - ts
            assert saved[0] != lower(now, enc)[0]
            timings = {}
            for arm in ["update", "full"][:: 1 if t["id"] % 2 else -1]:
                ts = time.perf_counter_ns()
                for _ in range(300):
                    if arm == "full":
                        fresh = lower(now, enc)
                    else:
                        changed = update(sig, saved, now, enc)
                timings[arm] = (time.perf_counter_ns() - ts) / 300
            assert changed == fresh
            result.append(dict(id=t["id"], read=read, **timings))
    (P / "incremental.json").write_text(json.dumps(result, indent=1) + "\n")


if __name__ == "__main__":
    main()
