"""Check recorded Phase 12 evidence. No inference, network, or fixture writes."""

from pathlib import Path
import json
import re

P = Path(__file__).resolve().parents[1] / "reports/phase12/raw"


def rows(name):
    return list(map(json.loads, (P / (name + ".jsonl")).read_text().splitlines()))


def main():
    tests = (P / "baseline/tests.txt").read_text()
    assert sum(map(int, re.findall(r"ok\. (\d+) passed", tests))) == 68
    effects = [e for t in rows("baseline/transitions") for e in t["rows"]]
    assert len(effects) == 1479 and sum(not e.get("negative") for e in effects) == 1299
    assert not any(e["mismatch"] for e in effects if not e.get("negative"))
    digests = set()
    for n in [1, 2]:
        for i in range(5):
            for f in [
                f"baseline/{i + 1}-{n}",
                f"control/before-{i}-{n}",
                f"control/after-{i}-{n}",
            ]:
                last = rows(f)[-1]
                assert last["episodes"] == 1000000
                digests.add(tuple(last["digests"]))
    assert len(digests) == 1
    data = rows("results")
    assert sorted(r["i"] for r in data) == list(range(24))
    test = [r for r in data if not r["development"] and not r["partial"]]
    assert len(test) == 16
    for r in data:
        assert set(r["modes"]) == set("ABCDEFG")
        keys = {(tuple(v["x"]), v["a"]) for v in r["modes"]["F"]["answers"]}
        for m in r["modes"].values():
            assert [v["limit"] for v in m["curve"]] == [0, 10, 25, 50, 100, 250]
            assert len(m.get("history", [])) <= 250
            assert not keys.intersection(
                (tuple(q["x"]), q["a"]) for q in m.get("history", [])
            )
    answers = [q for r in test for q in r["modes"]["F"]["answers"]]
    assert len(answers) == 350 and sum(not q["correct"] for q in answers) == 3
    audit = json.loads((P / "posthoc.json").read_text())
    assert len(audit) == 16 and sum(v["confirm_calls"] for v in audit) == 361
    assert all(
        v["before"]["verified"] == 0 and v["after"]["verified_wrong"] == 0
        for v in audit
    )
    assert sum(v["after"]["verified"] for v in audit) == 350
    assert len(rows("agent")) == 80 and len(rows("agent_calls")) == 80
    assert len(rows("proposals")) == 60 and len(rows("priors")) == 24
    assert sum(v["usd"] for v in rows("agent_calls") + rows("proposals")) == 0
    assert len(rows("experience")) == 16
    assert all(
        v["trajectory_verified"] and v["source"] == "independently_replayed"
        for v in rows("experience")
    )
    print("Recorded checks passed, including the three historical prediction errors.")


if __name__ == "__main__":
    main()
