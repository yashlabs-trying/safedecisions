"""Mathematical adapter transfer curriculum with persistent checkpoints."""
from __future__ import annotations
import argparse, json, os, shutil, signal, time
from pathlib import Path
from phase25 import math_curriculum as MC
from phase25 import sealed_worlds25 as S
from phase25.run_phase25 import run_one, aggregate
from phase24.memory import PersistentMechanismMemory

class MathWorld(S.SealedWorld25):
    def __init__(self, spec):
        super().__init__(spec)
        self.kind = spec["kind"]
    def try_step(self, state, label):
        if self.kind != "math_misleading":
            return super().try_step(state, label)
        role = self._role_by_label.get(label)
        x, v = state
        if role == "impulse":
            return ((x + v) % 17, (v - x + (x * v) % 5) % 17), True
        if role == "kick":
            return ((x + 2 * v + 1) % 17, (v + x + (v * v) % 7) % 17), True
        if role == "reset":
            return ((x - v) % 17, (v + 3 * x) % 17), True
        return state, False

def world_factory(eid):
    spec = SPEC_MAP[eid]; return MathWorld(spec)

def _make_specs():
    global SPEC_MAP
    tr = MC.training_specs(); ho = MC.holdout_specs()
    SPEC_MAP = {s["id"]: s for s in tr + ho}
    return tr, ho

def eval_checkpoint(cfg, memory_path, checkpoint, holdouts, seed=2026, budget=80, timeout=2.0):
    base_stats = None; base_A = 0; base_B = 0
    cls = PersistentMechanismMemory
    if memory_path and Path(memory_path).exists():
        bm = cls(memory_path, run_id="base"); base_stats = dict(bm.summary()["stats"])
        base_A = bm.summary()["memory_A_count"]; base_B = bm.summary()["memory_B_count"]
    records = []; deltas = {k: 0 for k in ["retrievals", "challenges", "accepted", "rejected", "revocations", "promotions", "adaptations", "writes"]}
    for i, spec in enumerate(holdouts):
        tmp = f"/tmp/p25_math_eval_{cfg}_{checkpoint}_{i}_{time.time_ns()}.json"; mem = None
        if cfg in ("H", "I"):
            if memory_path and Path(memory_path).exists():
                shutil.copy2(memory_path, tmp)
            mem = cls(tmp, run_id=f"eval-{cfg}-{checkpoint}-{i}")
            mem.persist()
        r = run_one(spec, cfg, budget, seed, i, timeout=timeout, memory=mem, world_factory=world_factory)
        records.append(r)
        if mem is not None:
            st = mem.summary()["stats"]
            for k in deltas:
                deltas[k] += st.get(k, 0) - (base_stats.get(k, 0) if base_stats else 0)
        try: os.remove(tmp)
        except OSError: pass
    agg = aggregate(records)
    # heldout split metrics
    aff = [r for r in records if r["category"] == "mathematical_dynamic"]
    mis = [r for r in records if r["category"] == "changed_semantics"]
    mem_summary = None
    if memory_path and Path(memory_path).exists():
        bm = cls(memory_path, run_id="summary"); mem_summary = bm.summary()
    return {"checkpoint": checkpoint, "config": cfg, "aggregate": agg,
            "memory_before": {"stats": base_stats, "memory_A": base_A, "memory_B": base_B},
            "memory_eval_deltas": deltas, "memory_summary": mem_summary,
            "affine": aggregate(aff), "changed_semantics": aggregate(mis), "records": records}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/phase25-unified-mathematical-engine/raw/math_curriculum_results.json")
    ap.add_argument("--memdir", default="reports/phase25-unified-mathematical-engine/raw/math_memory")
    ap.add_argument("--budget", type=int, default=80)
    ap.add_argument("--eval_budget", type=int, default=80)
    ap.add_argument("--timeout", type=float, default=2.0)
    args = ap.parse_args()
    tr, ho = _make_specs(); Path(args.memdir).mkdir(parents=True, exist_ok=True)
    results = []; tr_records = []; t0 = time.perf_counter()
    methods = [("A_cold", "D"), ("B_math_memory", "H"), ("C_math_memory_adversarial", "I")]
    for method, cfg in methods:
        mem_path = str(Path(args.memdir) / f"{method}.json")
        if os.path.exists(mem_path): os.remove(mem_path)
        if cfg in ("H", "I"):
            PersistentMechanismMemory(mem_path, run_id="init").persist()
        trained = 0
        for cp in [0, 10, 25, 50, 100]:
            ev = eval_checkpoint(cfg, mem_path if cfg in ("H", "I") else None, cp, ho, budget=args.eval_budget, timeout=args.timeout)
            ev["method"] = method; results.append(ev)
            print(f"MATHCUR {method} cp={cp} comp={ev['aggregate']['construction_success']}/{ev['aggregate']['n']} acc={ev['aggregate']['accuracy_pct']} hall={ev['aggregate']['hallucination_pct']} cov={ev['aggregate']['coverage_pct']} sp={ev['aggregate']['spatial_model_used']} mem={ev['memory_before']['stats']}", flush=True)
            if cp == 100: break
            target = 100 if cp == 50 else {0: 10, 10: 25, 25: 50}[cp]
            while trained < target:
                spec = tr[trained]
                m = None
                if cfg in ("H", "I"):
                    m = PersistentMechanismMemory(mem_path, run_id=f"train-{trained}")
                r = run_one(spec, method+"_train" if False else cfg, args.budget, 2026 + trained * 31, trained, timeout=args.timeout, memory=m, world_factory=world_factory)
                tr_records.append({"method": method, "train_index": trained, "id": spec["id"],
                                   "construction": r["construction_success"], "spatial": r["spatial_model_used"],
                                   "math_prior_used": r["math_memory_prior_used"],
                                   "math_memory_written": r["math_memory_written"],
                                   "math_memory_retrieved": r["math_memory_retrieved"],
                                   "acc": r["open_loop"]["transition_accuracy_pct"], "wall": r["wall_seconds_total"],
                                   "timed_out": r["timed_out"], "error": r["error"]})
                trained += 1
                if trained % 10 == 0:
                    print(f"TRAIN {method} {trained}/100 prior_used={sum(1 for x in tr_records if x['method']==method and x['math_prior_used'])} written={sum(1 for x in tr_records if x['method']==method and x['math_memory_written'])}", flush=True)
        if cfg in ("H", "I") and Path(mem_path).exists():
            shutil.copy2(mem_path, Path(args.memdir) / f"{method}_final_snapshot.json")
    payload = {"schema": "phase25_math_curriculum_v1", "manifest": MC.manifest(), "elapsed_seconds": round(time.perf_counter()-t0,2),
               "budget": args.budget, "eval_budget": args.eval_budget, "evaluations": results,
               "training_records": tr_records}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(payload, indent=1, default=str))
    print("WROTE", args.out, "elapsed", payload["elapsed_seconds"])
if __name__ == "__main__":
    main()
