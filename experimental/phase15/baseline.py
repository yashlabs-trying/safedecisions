"""Unchanged historical controls, no model or new policy."""

import sys, json, hashlib
from pathlib import Path

sys.path.insert(0, "experimental/phase14")
import study, base

P = Path("reports/phase15/raw")
P.mkdir(parents=True, exist_ok=True)
archive = {}
for f in sorted(
    list(Path("experimental/phase14").glob("*.py")) + list(base.P.parent.rglob("*"))
):
    if f.is_file():
        raw = f.read_bytes()
        archive[str(f)] = hashlib.sha256(raw).hexdigest()
        if f.suffix == ".jsonl":
            list(map(json.loads, raw.splitlines()))
(P / "baseline_hashes.json").write_text(json.dumps(archive, indent=1) + "\n")
old = json.loads((base.old / "manifest.json").read_text())["tasks"]
direct = [base.agent13.trial(t, "P", None) for t in old]
assert len(direct) == 63 and all(r["ok"] and not r["physical"] for r in direct)
tasks = json.loads((base.P / "manifest.json").read_text())
with (P / "baseline.jsonl").open("w") as f:
    for r in direct:
        print(json.dumps(r), file=f)
    for arm in ("F", "G"):
        rows = [study.trial(t, arm, None) for t in tasks if t["split"] == "final"]
        assert len(rows) == 60 and sum(r["ok"] for r in rows) == 48
        print(
            arm,
            sum(r["wall"] for r in rows) / 48e9,
            sum(r["probes"] for r in rows),
            sum(r["plan"].get("transitions", 0) for r in rows),
        )
        for r in rows:
            print(json.dumps(r), file=f)
for a in ("A", "E", "F", "G"):
    v = [r for r in base.rows("final") if r["arm"] == a]
    print("archive", a, sum(r["ok"] for r in v), sum(r["wall"] for r in v) / 1e9)
