import json
import subprocess
from pathlib import Path

ROOT = Path("/mnt/c/Users/yashs/safedecisions")
BIN = Path.home() / "sd-target/release/safedecisions"
TASKS = sorted(p for p in (ROOT / "tasks").glob("*.json") if p.name != "manifest.json")
chosen = []
for prefix in ("inference", "health", "repo", "perm", "resource"):
    chosen.extend([p for p in TASKS if p.name.startswith(prefix)][:6])


def goal_reached(name, final, spec):
    if name.startswith("inference"):
        return bool(final.get("healthy"))
    if name.startswith("health"):
        vals = [v for k, v in final.items() if k.startswith("healthy(")]
        return bool(vals) and all(vals)
    if name.startswith("repo"):
        vals = [v for k, v in final.items() if k.startswith("dirty(")]
        return all(not v for v in vals)
    if name.startswith("perm"):
        return final.get("granted", 0) >= spec["constants"]["need"] and bool(final.get("within_policy"))
    if name.startswith("resource"):
        return final.get("resource", 0) >= spec["constants"]["target"]
    return False


for p in chosen:
    spec = json.loads(p.read_text())
    init = json.loads(subprocess.run([str(BIN), "simulate", str(p), "--steps", "0"],
                                     capture_output=True, text=True).stdout)["final_state"]
    pl = json.loads(subprocess.run([str(BIN), "plan", str(p), "--algo", "bfs",
                                    "--horizon", str(spec.get("horizon", 10)),
                                    "--budget", "20000"], capture_output=True, text=True).stdout)
    print(f"{spec['name']:14} initial_goal={goal_reached(spec['name'], init, spec)!s:5} "
          f"found={pl['found']!s:5} term={pl['termination']:18} plan={pl['plan']}")
