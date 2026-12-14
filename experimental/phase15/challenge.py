"""Independent cold-action readbacks. Counterexamples do not feed the frozen trial."""

import tempfile, json, time, copy
from pathlib import Path
from world import P, setup, execute, ready, protected
from model import refine
from study import sample
from discover import goal


def main():
    tasks = json.loads((P / "manifest.json").read_text())
    with (P / "effects.jsonl").open("w") as out:
        for row in map(json.loads, (P / "final.jsonl").read_text().splitlines()):
            if row["arm"] != "F" or not row["graph"]:
                continue
            t = tasks[row["id"]]
            info = row["info"]["nodes"]
            checks = []
            for mode in ["prior", "confirmed"]:
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    setup(root, t)
                    for j, (x, arg) in enumerate(row["plan"]):
                        start = time.perf_counter_ns()
                        trial = execute(root, t, [(x, 1 if mode == "prior" else arg)])
                        observed = [ready(root, y, t["nodes"][y]["kind"]) for y in info]
                        safe = protected(root)
                        checks.append(
                            dict(
                                mode=mode,
                                x=x,
                                observed=observed,
                                expected=row["solver"]["states"][j + 1],
                                trace=trial,
                                safe=safe,
                                ns=time.perf_counter_ns() - start,
                            )
                        )
                        assert safe and trial
            # Same interface, new layout and inverted actuation. Never used as training feedback.
            transfers = []
            for x, claim in row["claims"].items():
                for flip in [False, True]:
                    altered = copy.deepcopy(t)
                    altered["nodes"][x]["polarity"] ^= int(flip)
                    stale = sample(altered, x, 0, 1 ^ claim["polarity"])
                    learned = refine(
                        lambda initial, arg: sample(altered, x, initial, arg)
                    )
                    new = sample(altered, x, 0, 1 ^ learned["polarity"])
                    assert new == 1 and stale == int(not flip)
                    transfers.append(
                        dict(
                            flip=flip,
                            old=claim["polarity"],
                            old_result=stale,
                            new=learned,
                            validated=new,
                        )
                    )
            print(
                json.dumps(dict(id=t["id"], checks=checks, transfer=transfers)),
                file=out,
                flush=True,
            )
    # Diagnostic only. Four historical misses and explicitly scripted answers for ambiguous wording.
    lang = []
    for i, text in enumerate(
        [
            "Make cache work again without touching settings or records, quickly.",
            "Revive cache as cheaply as possible, leaving records and settings alone.",
            "Return cache to service at minimum latency while preserving data and settings.",
            "Get cache online at lowest cost without changing settings or saved records.",
        ]
    ):
        q = goal(text, ["cache"])
        lang.append(dict(text=text, intent=q, expected=["time", "cost"][i % 2]))
    (P / "historical_language.json").write_text(json.dumps(lang, indent=1) + "\n")


if __name__ == "__main__":
    main()
