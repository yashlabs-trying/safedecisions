import json
import math

from accounting import interval
from evaluate import OUT, load


def summarize():
    rows = load("agent")
    arms = {}
    for r in rows:
        assert r["output"] <= 29 and r["usd"] == 0
        arm = arms.setdefault(r["mode"], {})
        assert r["i"] not in arm
        arm[r["i"]] = r
    assert set(arms) == {"plain", "reason", "manual", "random", "adaptive"}
    out = {}
    for mode, arm in arms.items():
        assert arm.keys() == arms["plain"].keys()
        assert all(row["pair"] == arms["plain"][i]["pair"] for i, row in arm.items())
        n = len(arm)
        k = sum(row["success"] for row in arm.values())
        wins = sum(row["success"] and not arms["plain"][i]["success"] for i, row in arm.items())
        losses = sum(not row["success"] and arms["plain"][i]["success"] for i, row in arm.items())
        pairs = wins + losses
        p = min(1, 2 * sum(math.comb(pairs, j) for j in range(min(wins, losses) + 1)) / (2**pairs))
        totals = {
            key: sum(row[key] for row in arm.values())
            for key in (
                "input",
                "output",
                "ms",
                "real_calls",
                "grading_ms",
                "exploration_ms",
                "calls",
                "usd",
            )
        }
        tokens = totals["input"] + totals["output"]
        wall = sum(totals[key] for key in ["ms", "exploration_ms", "grading_ms"])
        out[mode] = dict(
            **totals,
            n=n,
            k=k,
            interval=interval(k, n),
            wins=wins,
            losses=losses,
            paired_p=p,
            ms_per_success=wall / k if k else None,
            tokens_per_success=tokens / k if k else None,
        )
    (OUT / "agent_summary.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    summarize()
