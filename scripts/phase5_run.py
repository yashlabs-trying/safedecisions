"""Resumable Phase 5 benchmark entry point.

Modes:
  smoke  - regenerate/freeze the assignment suite
  rapid  - planner + CP-SAT + Fast Downward + snapshot on all 42 tasks
  full   - rapid + dynamic + fidelity + scaling
  stress - full plus 500/1000-entity CP-SAT probes
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
SCRIPTS = ROOT / "scripts"


def run(script, *args):
    print(f"[phase5] {script} {' '.join(args)}", flush=True)
    p = subprocess.run([PY, str(SCRIPTS / script), *args], cwd=str(ROOT))
    if p.returncode != 0:
        raise SystemExit(p.returncode)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "rapid"
    run("phase5_gen.py")
    if mode == "smoke":
        run("phase5_planner.py", "dev")
        return
    run("phase5_planner.py")
    run("phase5_cpsat.py")
    run("phase5_pddl.py")
    run("phase5_snapshot.py")
    if mode in ("full", "stress"):
        run("phase5_dynamic.py")
        run("phase5_fidelity.py")
        run("phase5_scaling.py")
    if mode == "stress":
        run("phase5_scaling_big.py")


if __name__ == "__main__":
    main()
