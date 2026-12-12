"""Dynamic-event replanning: remove a slot after a plan, replan from clean state."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p
import phase5_planner as pp
import phase5_cpsat as pc
import phase5_snapshot as ps

RAW = p.RAW


def main():
    man = json.loads((RAW / "phase5_manifest.json").read_text())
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
                     "product_timeout": prod["timed_out"],
                     "cpsat_success": cp["success"], "cpsat_status": cp["status"],
                     "cpsat_wall": cp["wall_s"],
                     "snapshot_success": snap["success"],
                     "snapshot_ops": snap["native_ops"]})
        print(rows[-1], flush=True)
    (RAW / "dynamic.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
