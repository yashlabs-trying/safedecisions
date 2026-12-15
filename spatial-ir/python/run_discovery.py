"""Frozen Level C discovery qualification run (36 synthetic environments, 7 budgets)."""
import sys, os, json, time, hashlib, math, statistics
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from spatial_ir_lab import worlds, discovery_eval, discovery

OUT = ROOT / "reports" / "spatial-ir"
RAW = OUT / "raw"
for d in [RAW, OUT / "evidence", OUT / "traces", RAW / "observation_datasets", RAW / "discovered_equations"]:
    d.mkdir(parents=True, exist_ok=True)

BUDGETS = [10, 25, 50, 100, 250, 500, 1000]

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    freeze = {
        "frozen_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "files": {},
        "envs": [e.id for e in worlds.ENVS],
        "budgets": BUDGETS,
        "heldout_ids": [e.id for e in worlds.ENVS if e.split == "holdout"],
    }
    for rel in ["spatial-ir/python/spatial_ir_lab/discovery.py", "spatial-ir/python/spatial_ir_lab/worlds.py",
                "spatial-ir/python/spatial_ir_lab/discovery_eval.py", "spatial-ir/python/run_discovery.py"]:
        freeze["files"][rel] = sha256_file(ROOT / rel)
    (RAW / "discovery_freeze_manifest.json").write_text(json.dumps(freeze, indent=2))

    # Save observation datasets for budget 1000 (no ground-truth equations included).
    for env in worlds.ENVS:
        trajs, info = discovery_eval.make_budget_data(env, 1000)
        arrays = {}
        for k, tr in enumerate(trajs):
            arrays[f"t_{k}"] = tr.t
            arrays[f"X_{k}"] = tr.X
            if tr.U is not None:
                arrays[f"U_{k}"] = tr.U
        np.savez_compressed(RAW / "observation_datasets" / f"{env.id}_b1000.npz", **arrays)
        (RAW / "observation_datasets" / f"{env.id}_b1000.meta.json").write_text(json.dumps({
            "env_id": env.id, "category": env.category, "split": env.split,
            "state_names": env.state_names, "state_units": env.state_units,
            "control_names": env.control_names, "control_units": env.control_units,
            "synthetic": True, "seed_note": "seed = 2026 + budget*7 for budget 1000",
            "data": info, "noise_std": env.noise_std, "t_end": env.t_end,
        }, indent=2))

    results = []
    for env in worlds.ENVS:
        for b in BUDGETS:
            r = discovery_eval.evaluate_env(env, b)
            # Store compiled world separately to keep result JSON compact.
            world = r.pop("compiled_world", None)
            if world is not None and r["status"] == "SUPPORTED":
                (RAW / "discovered_equations" / f"{env.id}_b{b}.json").write_text(json.dumps(world, indent=2))
            r["compiled_world_path"] = f"raw/discovered_equations/{env.id}_b{b}.json" if (world is not None and r["status"] == "SUPPORTED") else None
            results.append(r)
            print(f"{env.id:36s} b={b:4d} {r['status']:9s} {r['outcome']:28s} err={r['max_heldout_relative_error']} exp={r['expanded']}", flush=True)
    (RAW / "discovery_results.json").write_text(json.dumps(results, indent=1))

    # Summaries.
    def summarize(rows):
        n = len(rows)
        out = {"n": n}
        for key in ["discovered_within_tolerance", "wrong_supported_model", "false_refusal", "correct_refusal", "silent_wrong_model", "unexpected_accurate_model"]:
            c = sum(1 for r in rows if r["outcome"] == key)
            out[key] = c
            out[key + "_rate"] = c / n if n else 0.0
        out["supported"] = sum(1 for r in rows if r["status"] == "SUPPORTED")
        out["expanded"] = sum(1 for r in rows if r["expanded"])
        errs = [r["max_heldout_relative_error"] for r in rows if r["max_heldout_relative_error"] is not None]
        out["median_heldout_error"] = statistics.median(errs) if errs else None
        out["mean_discovery_s"] = statistics.mean([r["discovery_elapsed_s"] for r in rows]) if rows else None
        out["total_samples"] = sum(r["data"]["total_samples"] for r in rows)
        out["independent_trajectories"] = sum(r["data"]["independent_trajectories"] for r in rows)
        return out

    summary = {"overall": summarize(results), "by_budget": {}, "by_split": {}, "by_category": {}, "by_task_type": {}}
    for b in BUDGETS:
        rows = [r for r in results if r["budget"] == b]
        summary["by_budget"][str(b)] = summarize(rows)
        for sp in ["dev", "holdout"]:
            summary["by_budget"][f"{b}_{sp}"] = summarize([r for r in rows if r["split"] == sp])
        for tt in sorted(set(r["task_type"] for r in results)):
            summary["by_task_type"][f"{b}_{tt}"] = summarize([r for r in rows if r["budget"] == b and r["task_type"] == tt])
    for sp in ["dev", "holdout"]:
        summary["by_split"][sp] = summarize([r for r in results if r["split"] == sp])
    for cat in sorted(set(r["category"] for r in results)):
        summary["by_category"][cat] = summarize([r for r in results if r["category"] == cat])
    (RAW / "discovery_summary.json").write_text(json.dumps(summary, indent=2))
    print("\nSUMMARY overall:", json.dumps(summary["overall"], indent=1))
    for b in BUDGETS:
        s = summary["by_budget"][str(b)]
        print(f"B={b:4d} success={s['discovered_within_tolerance']}/{s['n']} wrong={s['wrong_supported_model']} false_ref={s['false_refusal']} silent={s['silent_wrong_model']} correct_ref={s['correct_refusal']} unexp_acc={s['unexpected_accurate_model']} expanded={s['expanded']}")

if __name__ == "__main__":
    main()
