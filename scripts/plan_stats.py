import json
import subprocess
from pathlib import Path

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
BIN = Path.home() / "sd-target/release/safedecisions"
OUT = ROOT / "reports/phase1/raw"


def plan_stats(results_file, domain):
    data = json.loads((OUT / results_file).read_text())
    rows = []
    for r in data["results"]:
        if not r.get("planned"):
            continue
        spec = OUT / f"{domain}_specs" / f"{r['task']}.json"
        spec_json = json.loads(spec.read_text())
        p = subprocess.run(
            [str(BIN), "plan", str(spec), "--algo", "bfs",
             "--horizon", str(spec_json.get("horizon", 10)), "--budget", "200000"],
            capture_output=True, text=True)
        if p.returncode != 0:
            continue
        pl = json.loads(p.stdout)
        rows.append({
            "task": r["task"],
            "plan_len": len(pl["plan"]),
            "expanded": pl["expanded"],
            "generated": pl["generated"],
            "unique_states": pl["unique_states"],
            "elapsed_ms": pl["elapsed_ms"],
        })
    return rows


rows = plan_stats("sqlite_results.json", "sqlite") + plan_stats("git_results.json", "git")
(OUT / "plan_stats.json").write_text(json.dumps(rows, indent=2))
for domain, prefix in (("sqlite", "sqlite_"), ("git", "git_")):
    rs = [r for r in rows if r["task"].startswith(prefix)]
    print(domain, "tasks", len(rs), "sum_expanded", sum(r["expanded"] for r in rs),
          "mean_expanded", round(sum(r["expanded"] for r in rs) / max(len(rs), 1), 2),
          "max_expanded", max((r["expanded"] for r in rs), default=0),
          "mean_plan_len", round(sum(r["plan_len"] for r in rs) / max(len(rs), 1), 2))
