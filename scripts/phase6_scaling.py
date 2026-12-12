"""Phase 6 optimized-product scaling."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p
import phase5_planner as pp
import phase5_cpsat as pc

RAW6 = p.ROOT / "reports/phase6/raw"
SIZES = [8, 10, 12, 16, 20, 24, 32, 50, 100, 250]


def main():
    rows = []
    for n in SIZES:
        t = p.make_task(f"p6scale_{n}", "deploy", n, n, 9000 + n)
        pr = pp.run(t, timeout=10)
        cp = pc.solve(t)
        row = {"n": n, "product_success": pr["success"],
               "product_wall": pr["wall_s"], "product_termination": pr.get("termination"),
               "product_expanded": pr.get("expanded"),
               "cpsat_success": cp["success"], "cpsat_status": cp["status"],
               "cpsat_wall": cp["wall_s"]}
        rows.append(row)
        print(row, flush=True)
    (RAW6 / "scaling_new.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
