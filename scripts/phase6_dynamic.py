"""Phase 6 optimized product dynamic replanning."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p
import phase5_planner as pp
import phase5_cpsat as pc
import phase5_snapshot as ps

RAW6 = p.ROOT / "reports/phase6/raw"


def main():
    man = json.loads((p.RAW / "phase5_manifest.json").read_text())
    tasks = [t for t in man["dev"] + man["sealed"] if t["category"] == "dynamic"]
    rows = []
    for t in tasks:
        ev = t.get("dynamic_event") or {"remove_slot": 0}
        blocked = {ev["remove_slot"]}
        prod = pp.run(t, timeout=10, blocked=blocked)
        cp = pc.solve(t, blocked=blocked)
        snap = ps.run(t, blocked=blocked)
        rows.append({"task": t["id"], "event": ev, "blocked": sorted(blocked),
                     "product_success": prod["success"], "product_wall": prod["wall_s"],
                     "product_termination": prod.get("termination"),
                     "cpsat_success": cp["success"], "cpsat_status": cp["status"],
                     "cpsat_wall": cp["wall_s"], "snapshot_success": snap["success"],
                     "snapshot_ops": snap["native_ops"]})
        print(rows[-1], flush=True)
    (RAW6 / "dynamic_new.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
