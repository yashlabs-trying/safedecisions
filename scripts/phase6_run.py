"""Resumable Phase 6 runner.

Modes: smoke, reproduce, full
  smoke     - exact retest only
  reproduce  - retest + dynamic + fidelity
  full       - retest + dynamic + fidelity + scaling + blind + historical
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
PY = sys.executable


def run(name):
    print(f"[phase6] {name}", flush=True)
    p = subprocess.run([PY, str(SCRIPTS / name)], cwd=str(ROOT))
    if p.returncode != 0:
        raise SystemExit(p.returncode)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "reproduce"
    run("phase6_retest.py")
    if mode == "smoke":
        return
    run("phase6_dynamic.py")
    run("phase5_fidelity.py")
    if mode == "full":
        run("phase6_scaling.py")
        run("phase6_blind.py")
        run("phase6_historical.py")
        run("phase6_phase3.py")


if __name__ == "__main__":
    main()
