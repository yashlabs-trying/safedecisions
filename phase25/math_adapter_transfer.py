"""Direct mathematical-adapter transfer experiment using actual Spatial IR bridge + Phase24 memory.

Bypasses slow Phase24 exploration to isolate mathematical support reuse and adversarial
revalidation on affine and changed-semantics environments. Engine-level main benchmark
memory remains blank isolated; this is the dedicated transfer experiment.
"""
from __future__ import annotations
import copy, json, os, random, shutil, time
from pathlib import Path
from types import SimpleNamespace
from phase25 import math_curriculum as MC
from phase25 import sealed_worlds25 as S
from phase25.spatial_bridge import fit_spatial_difference_model
from phase24.memory import PersistentMechanismMemory
from phase25.run_math_curriculum import MathWorld

SCHEMA = {"n_obs": 2, "n_actions": 3, "obs_types": ["int", "int"]}

def collect_transitions(world, labels, n_actions=80, seed=1):
    rng = random.Random(seed); state = tuple(world.initial()); trs = []
    for i in range(n_actions):
        lab = labels[i % len(labels)] if i < 12 else rng.choice(labels)
        before = tuple(world.observe_state(state))
        ns, ok = world.try_step(state, lab)
        if ok: state = tuple(ns)
        after = tuple(world.observe_state(state))
        trs.append(SimpleNamespace(before_obs=before, after_obs=after, action=lab, accepted=bool(ok),
                                   reward=world.reward(state), terminated=bool(world.terminated(state)),
                                   invariants=tuple(bool(x) for x in world.invariants(state))))
    return trs

def evaluate_model(model, world, labels, n_steps=300, seed=99):
    if model is None: return False, 0.0
    rng = random.Random(seed); state = tuple(world.initial()); obs = tuple(world.observe_state(state)); matched = 0
    try:
        mstate = tuple(model.initial)
        for i in range(n_steps):
            lab = rng.choice(labels)
            ns, ok = world.try_step(state, lab)
            if ok: state = tuple(ns)
            truth = tuple(world.observe_state(state))
            done_a = len(state) == 0
            out = model.step(tuple(mstate), lab)
            if not out.accepted: pred_exp = tuple(mstate[:len(obs)])
            else: pred_exp = tuple(out.state[:len(obs)])
            if pred_exp == truth and bool(out.accepted) == bool(ok): matched += 1
            mstate = tuple(out.state) if out.accepted else tuple(mstate)
        return matched == n_steps, 100.0 * matched / n_steps
    except Exception:
        return False, 0.0

def _world(spec):
    return MathWorld(spec)

def _write_memory(mem, info, env_id):
    support = info.get("support") or []
    fam = "spatial_support::" + "||".join(support)
    params = {"support_size": len(support)}
    for i, row in enumerate(info.get("coefficients") or []):
        for j, val in enumerate(row if isinstance(row, list) else []):
            if isinstance(val, (int, float, bool)): params[f"c_{i}_{j}"] = val
    p = mem.write_pattern(fam, params, SCHEMA, env_id, source="math_adapter_transfer")
    return mem.record_accept(p["id"], env_id, adapted_params=params, reason="fit_exact")

def _retrieve_support(mem, env_id):
    r = mem.retrieve(SCHEMA, limit=16); found = []
    for p in r:
        mem.challenge(p["id"], env_id)
        fam = p.get("family", "")
        if fam.startswith("spatial_support::"):
            found.append((p["id"], [x for x in fam.split("spatial_support::", 1)[1].split("||") if x]))
    return found

def eval_holdout(specs, memory_path, adversarial=False, use_prior=True):
    mem = None; base_stats = None
    if memory_path is not None:
        tmp = f"/tmp/p25_mathadapter_eval_{time.time_ns()}.json"
        if Path(memory_path).exists(): shutil.copy2(memory_path, tmp)
        mem = PersistentMechanismMemory(tmp, run_id="eval"); mem.persist()
        base_stats = dict(mem.summary()["stats"])
    rows = []
    for i, spec in enumerate(specs):
        w = _world(spec); labels = list(w.labels()); trs = collect_transitions(w, labels, 60, seed=11 + i)
        prior = None; prior_ids = []
        if use_prior and mem is not None:
            got = _retrieve_support(mem, spec["id"])
            if got:
                prior_ids = [x[0] for x in got]; prior = got[0][1]
        t0 = time.perf_counter()
        model, info, err = fit_spatial_difference_model(trs, labels, tuple(w.observe_state(w.initial())), spec["id"],
                                                         prior_support=prior, tolerance=1e-4)
        fit_time = time.perf_counter() - t0
        used_prior = bool(info.get("prior_support_used")) if info else False
        if model is None and prior is not None:
            # prior failed; challenge/negative transfer and fallback
            for pid in prior_ids[:1]:
                if mem is not None:
                    mem.record_reject(pid, spec["id"], reason=f"prior_support_failed:{err}")
                    if adversarial: mem.revoke(pid, spec["id"], reason="adversarial_revalidation_failed")
            model2, info2, err2 = fit_spatial_difference_model(trs, labels, tuple(w.observe_state(w.initial())), spec["id"], prior_support=None, tolerance=1e-4)
            model = model2
        ok, acc = evaluate_model(model, w, labels, 300, seed=1000 + i)
        if ok and mem is not None and model is not None:
            if not used_prior:
                _write_memory(mem, info, spec["id"])
            else:
                # prior accepted after refit/validation
                for pid in prior_ids[:1]:
                    mem.record_accept(pid, spec["id"], adapted_params={"support_size": len(info.get("support") or [])}, reason="prior_refit_validated")
        rows.append({"id": spec["id"], "category": spec["category"], "success": bool(ok), "accuracy": acc,
                     "hypothesis_prior_used": used_prior, "fit_error": err, "fit_seconds": round(fit_time, 5),
                     "support": info.get("support") if info else None, "prior_retrieved": len(prior_ids)})
    mem_stats = mem.summary()["stats"] if mem is not None else None
    return rows, mem_stats

def main():
    train = MC.training_specs(); hold = MC.holdout_specs()
    out_dir = Path("reports/phase25-unified-mathematical-engine/raw/math_adapter_memory"); out_dir.mkdir(parents=True, exist_ok=True)
    base_path = str(out_dir / "training_memory.json")
    if os.path.exists(base_path): os.remove(base_path)
    mem = PersistentMechanismMemory(base_path, run_id="train"); mem.persist()
    train_records = []; checkpoints = [0, 10, 25, 50, 100]
    evals = []
    trained = 0
    for cp in checkpoints:
        # snapshot for evidence
        snap = out_dir / f"snapshot_cp{cp}.json"; shutil.copy2(base_path, snap)
        rows_cold, _ = eval_holdout(hold, None, use_prior=False)
        rows_H, stats_H = eval_holdout(hold, base_path, adversarial=False, use_prior=True)
        rows_I, stats_I = eval_holdout(hold, base_path, adversarial=True, use_prior=True)
        def summ(rows):
            aff = [r for r in rows if r["category"] == "mathematical_dynamic"]
            mis = [r for r in rows if r["category"] == "changed_semantics"]
            return {"n": len(rows), "success": sum(r["success"] for r in rows),
                    "affine_success": sum(r["success"] for r in aff), "affine_n": len(aff),
                    "changed_semantics_success": sum(r["success"] for r in mis), "changed_n": len(mis),
                    "prior_used": sum(r["hypothesis_prior_used"] for r in rows),
                    "mean_fit_seconds": round(sum(r["fit_seconds"] for r in rows) / len(rows), 5)}
        ev = {"checkpoint": cp, "cold": summ(rows_cold), "math_memory": summ(rows_H), "math_memory_adversarial": summ(rows_I),
              "memory_stats_H": stats_H, "memory_stats_I": stats_I,
              "H_rows": rows_H, "I_rows": rows_I, "cold_rows": rows_cold}
        evals.append(ev)
        print("MATHADAPTER cp", cp, {k: ev[k] for k in ("cold", "math_memory", "math_memory_adversarial")}, "Hstats", stats_H, "Istats", stats_I, flush=True)
        if cp == 100: break
        target = 100 if cp == 50 else {0: 10, 10: 25, 25: 50}[cp]
        while trained < target:
            spec = train[trained]; w = _world(spec); labels = list(w.labels())
            trs = collect_transitions(w, labels, 80, seed=500 + trained)
            model, info, err = fit_spatial_difference_model(trs, labels, tuple(w.observe_state(w.initial())), spec["id"])
            ok, acc = evaluate_model(model, w, labels, 100, seed=900 + trained)
            if model is not None and ok:
                _write_memory(mem, info, spec["id"])
            train_records.append({"index": trained, "id": spec["id"], "fit_success": model is not None,
                                  "validated_strict": bool(ok), "accuracy": acc, "error": err,
                                  "support": info.get("support") if info else None})
            trained += 1
            if trained % 25 == 0: print("TRAIN", trained, "memory", mem.summary()["stats"], flush=True)
    payload = {"schema": "phase25_math_adapter_transfer_v1", "checkpoints": checkpoints,
               "manifest": MC.manifest(), "evaluations": evals, "training_records": train_records,
               "final_memory_summary": mem.summary()}
    Path("reports/phase25-unified-mathematical-engine/raw/math_adapter_transfer.json").write_text(json.dumps(payload, indent=1, default=str))
    print("WROTE math_adapter_transfer.json")

if __name__ == "__main__":
    main()
