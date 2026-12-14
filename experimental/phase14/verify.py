"""Cross-phase numerical checks. Run after review.py and the core regressions."""

from statistics import median
import json, re
from review import P, rows, interval, dump


def main():
    manifest = json.loads((P / "manifest.json").read_text())
    assert len(manifest) == 100
    sets = [
        {t["name"] for t in manifest if t["split"] == split}
        for split in ("dev", "diag", "final")
    ]
    assert len(set.union(*sets)) == sum(map(len, sets)) == 20
    assert all(t["i"] == i for i, t in enumerate(manifest))
    claims = {}
    for file, count in [
        ("history_calls", 177),
        ("final_calls", 360),
        ("sem_calls", 20),
        ("pilot_calls", 6),
    ]:
        logs = rows(file)
        assert len(logs) == len({r["key"] for r in logs}) == count
        assert not any(r["usd"] for r in logs)
    receipts = {r["key"]: r for r in rows("final_calls")}
    for row in rows("final"):
        for c in row["calls"]:
            receipt = receipts.pop(c["key"])
            assert all(c[k] == v for k, v in receipt.items())
        if row["arm"] == "F" and row["supported"]:
            assert (
                row["trace"] == row["plan"]["trajectory"]
                and row["plan"]["gap"] == 0
                and row["ready"]
            )
        if row["arm"] == "C" and row["supported"]:
            t = manifest[row["i"]]
            expected = [
                j
                for j, p in enumerate(t["menu"])
                if len(p) >= 2
                and p
                == ([] if t["policy"] == "none" else [t["policy"]])
                + [p[-2], "activate"]
                and p[-2] in ("patch", "rebuild")
            ]
            assert expected == row["verified"]
    assert not receipts
    assert len(rows("experience")) == 120 and all(
        x["reward"] is None for x in rows("experience")
    )
    for split in ["dev2", "diag2"]:
        assert len(rows(split)) == 40 and sum(r["ok"] for r in rows(split)) == 32
    for name, n in [("tests.txt", 10), ("tests13.txt", 7)]:
        log = (P / name).read_text()
        assert f"Ran {n} tests" in log and "OK" in log
    assert (
        sum(
            map(
                int,
                re.findall(r"ok\. (\d+) passed", (P / "core/tests.txt").read_text()),
            )
        )
        == 68
    )
    cases = [
        r for t in rows("core/transitions") for r in t["rows"] if not r.get("negative")
    ]
    assert len(cases) == 1299 and not any(r["mismatch"] for r in cases)
    tests = json.loads((P / "core/assignment_fidelity.json").read_text())
    assert tests["cases"] == 10000 and not tests["historical_disagreement"]
    digests = set()
    for n in [1, 2]:
        med = []
        for label in ["before", "after"]:
            rate = []
            for i in range(5):
                last = rows(f"control/{label}-{i}-{n}")[-1]
                assert last["episodes"] == 1000000
                digests.add(tuple(last["digests"]))
                rate.append(last["episodes"] / last["elapsed_s"])
            med.append(median(rate))
        claims[str(n)] = [med[0], med[1], med[1] / med[0]]
    assert len(digests) == 1
    assert len(rows("kernel")) == 750
    claims["kernel_us"] = [
        median(
            r["adaptive_us"]
            for r in rows("kernel")
            if r["n"] == 100000 and r["mode"] == mode and r["k"] == k
        )
        for mode, k in [("local", 1), ("fan", 100000)]
    ]
    claims["snapshot"] = [
        r for r in rows("core/F") if r["n"] == 1000000 and r.get("kind") == "snapshot"
    ]
    claims["zero_error_95"] = {
        str(n): interval(0, n)
        for n in [
            4,
            6,
            7,
            10,
            12,
            16,
            20,
            24,
            32,
            38,
            40,
            48,
            60,
            63,
            68,
            132,
            156,
            600,
            1299,
            10000,
        ]
    }
    dump("regression", claims)
    print(claims)
    for path in P.parent.glob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", path.read_text()):
            if not link.startswith("http"):
                assert (path.parent / link).exists(), link
    print("Checks passed")


if __name__ == "__main__":
    main()
