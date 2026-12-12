"""Fresh blind qualification set for Phase 6 (generated after optimization freeze)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_common as p
import phase5_planner as pp
import phase5_cpsat as pc
import phase5_pddl as pf

RAW6 = p.ROOT / "reports/phase6/raw"


def main():
    cats = ["deploy", "resource", "cross", "dynamic"]
    tasks = []
    for i in range(30):
        cat = cats[i % 4]
        n = 8 + (i // 4) * 2
        m = n + (1 if cat == "dynamic" else 0)
        dyn = {"remove_slot": i % max(1, m)} if cat == "dynamic" else None
        t = p.make_task(f"p6blind_{i:02d}", cat, n, m, 9100 + i, dyn_event=dyn)
        tasks.append(t)
    ordered = sorted(tasks, key=lambda t: (t["n"], t["id"]))
    for i, t in enumerate(ordered):
        t["difficulty"] = "hard" if i < 10 else "very_hard" if i < 20 else "extreme"
    # Freeze manifest before any planner result is observed.
    manifest = [{k: t[k] for k in ("id", "category", "n", "m", "feasible", "difficulty", "seed")}
                for t in tasks]
    (RAW6 / "blind_manifest.json").write_text(json.dumps(manifest, indent=2))
    rows = []
    for t in tasks:
        pr = pp.run(t, timeout=10)
        cp = pc.solve(t)
        fd = pf.run(t)
        row = {"task": t["id"], "category": t["category"], "n": t["n"],
               "difficulty": t["difficulty"], "feasible": t["feasible"],
               "product_success": pr["success"], "product_wall": pr["wall_s"],
               "product_termination": pr.get("termination"),
               "cpsat_success": cp["success"], "cpsat_status": cp["status"],
               "cpsat_wall": cp["wall_s"],
               "fd_success": fd["success"], "fd_wall": fd["wall_s"]}
        rows.append(row)
        print(row, flush=True)
    out = {"rows": rows, "summary": {
        "tasks": len(rows), "feasible": sum(r["feasible"] for r in rows),
        "product": sum(r["product_success"] for r in rows),
        "cpsat": sum(r["cpsat_success"] for r in rows),
        "fd": sum(r["fd_success"] for r in rows),
        "product_wall": sum(r["product_wall"] for r in rows),
        "cpsat_wall": sum(r["cpsat_wall"] for r in rows),
        "fd_wall": sum(r["fd_wall"] for r in rows)}}
    (RAW6 / "blind_results.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
