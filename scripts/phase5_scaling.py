"""Scaling curve for the Phase 5 assignment model."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p
import phase5_planner as pp
import phase5_cpsat as pc
import phase5_pddl as pf

RAW = p.RAW
SIZES = [8, 10, 12, 16, 20, 24, 32, 50, 100, 250]


def main():
    rows = []
    for n in SIZES:
        t = p.make_task(f"scale_{n}", "deploy", n, n, 9000 + n)
        # product planner (hard timeout)
        pr = pp.run(t, algo="astar", timeout=8)
        cp = pc.solve(t)
        fd = None
        if n <= 24:
            fd = pf.run(t)
        rows.append({
            "n": n, "m": n,
            "product_success": pr["success"], "product_timeout": pr["timed_out"],
            "product_wall": pr["wall_s"], "product_expanded": pr.get("expanded"),
            "cpsat_success": cp["success"], "cpsat_status": cp["status"],
            "cpsat_wall": cp["wall_s"], "cpsat_build": cp["build_s"],
            "fd_success": (fd or {}).get("success"), "fd_wall": (fd or {}).get("wall_s"),
        })
        print(rows[-1], flush=True)
    (RAW / "scaling.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
