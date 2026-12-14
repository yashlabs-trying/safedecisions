"""Different aggregation from analyze.py. Run against the completed archive."""

import random
import re
import sys
from collections import Counter

from analyze import data, dump, lines
from fixtures13 import P, manifest


def compare():
    assert manifest() == data("manifest")
    assert len(lines("experience")) == 588
    hist = data("historical")
    assert [sum(m["cost"]["probes"] for m in hist if m["mode"] == a) for a in "EF"] == [
        746,
        313,
    ]
    assert [sum(m["correct"] for m in hist if m["mode"] == a) for a in "EF"] == [
        347,
        347,
    ]
    assert (
        len(data("ledger")) == 361
        and sum(bool(v["prior"]) for v in data("ledger")) == 11
    )
    assert all(r["after"]["verified"] == r["after"]["n"] for r in data("posthoc12"))
    assert sum(r["n"] for r in data("matched")) == 350
    cores = lines("core/transitions")
    allowed = [q for c in cores for q in c["rows"] if not q.get("negative")]
    assert len(allowed) == 1299 and not any(q["mismatch"] for q in allowed)
    assert (
        sum(
            map(
                int,
                re.findall(r"ok\. (\d+) passed", (P / "core/tests.txt").read_text()),
            )
        )
        == 68
    )
    assert (
        len(lines("kernel")) == 750
        and data("core/assignment_fidelity")["cases"] == 10000
    )
    assert (
        len(
            {
                tuple(lines(f"core/{i}-{n}")[-1]["digests"])
                for i in range(1, 6)
                for n in [1, 2]
            }
        )
        == 1
    )
    assert all(v["records"] == 15 for v in data("sustain"))
    by = {}
    manifest_final = [c for c in manifest()["cases"] if c["split"] == "final"]
    common = Counter()
    for episode in lines("final"):
        i = episode["i"]
        e = episode["epoch"]
        group = [c for c in manifest_final if (c["i"], c["epoch"]) == (i, e)]
        assert len(group) == 14 and len(episode["results"]) == 11
        pair = by.setdefault(i, Counter())
        runs = {m["arm"]: m for m in episode["results"]}
        for j, c in enumerate(group):
            y = c["x"]
            for _ in range(c["steps"]):
                if y >= c["limit"] or y == c["hole"]:
                    break
                y += 1
            truth = [y, y == c["x"] + c["steps"]]
            assert episode["oracle"][j][0] == truth
            if c["level"] == 4:
                assert all(m["rows"][j]["status"] == "UNKNOWN" for m in runs.values())
                continue
            for a, m in runs.items():
                z = m["rows"][j]
                assert z["x"] == c["x"] and z["n"] == c["steps"]
                if z["status"] == "VERIFIED":
                    assert z["answer"] == truth
                pair[a] += int(z["first"] == truth)
            r = runs["full"]["rows"][j]
            if r["probes"] == 0:
                common["already_supported"] += 1
            if r["unseen"] and runs["p12"]["rows"][j]["unseen"]:
                common["shared"] += 1
                for a in ("p12", "full"):
                    common[a] += int(runs[a]["rows"][j]["first"] == truth)
            if r["first"] != truth and r["online"] != truth:
                common["still_wrong_or_unknown"] += 1
            if r["first"] != truth and r["online"] == truth:
                common["fixed"] += 1
            if r["first"] == truth and r["online"] != truth:
                common["lost"] += 1
        for a, m in runs.items():
            pair[a + "calls"] += len(m["calls"])
            pair[a + "wall"] += m["cold"]["wall"]
        common["direct_ns"] += sum(sum(q.values()) for y, q in episode["oracle"][:-1])
    assert len(by) == 21
    rng = random.Random(321)
    samples = [
        sum(r["full"] - r["p12"] for r in rng.choices(list(by.values()), k=21)) / 546
        for _ in range(10000)
    ]
    common["cluster_delta95"] = [sorted(samples)[i] for i in [249, 9749]]
    print(common)
    dump("audit", dict(common=common, by_environment=by))
    if "agents" in sys.argv:
        tasks = manifest()["tasks"]
        rows = lines("agents")
        assert len(lines("agents_calls")) == 315
        assert len(lines("repairs")) == 504
        for r, b in zip(rows, lines("repairs")):
            t = tasks[r["i"]]
            assert (r["i"], r["arm"]) == (b["i"], b["arm"])
            assert (
                r["ok"] == b["ok"] == (t["steps"][r["choice"]] == t["limit"] - t["x"])
            )
            assert r["model"].get("usd", 0) == 0
        print("Paired choices and secondary artifact verdicts agree.")


if __name__ == "__main__":
    compare()
