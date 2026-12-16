"""Persistent-memory curriculum experiment (0/10/25/50/100 prior environments)."""
from __future__ import annotations
import argparse, json, os, shutil, signal, time, hashlib
from pathlib import Path
from collections import Counter
from phase24 import curriculum24 as C
from phase24 import sealed_worlds24 as Q
from phase24.memory import PersistentMechanismMemory, SimpleParameterCache
from phase24.engine24 import construct_phase24
from phase24.run_phase24 import run_one, aggregate

class Timeout(BaseException): pass
def _h(sig, frame): raise Timeout("timeout")


def train_one(spec, cfg, budget, seed, memory):
    eid = spec["id"]; world = Q.SealedWorld(spec)
    t0 = time.perf_counter(); c0 = time.process_time(); timed = False; err = None
    old = signal.signal(signal.SIGALRM, _h); signal.setitimer(signal.ITIMER_REAL, 2.5)
    try:
        res = construct_phase24(cfg, eid, world, budget, seed=seed, memory=memory)
    except Timeout:
        timed = True; err = "timeout"; res = None
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"; res = None
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0); signal.signal(signal.SIGALRM, old)
    if res is None:
        return {"id": eid, "kind": spec["kind"], "config": cfg, "timed_out": timed, "error": err,
                "validated_latent": False, "actions": 0, "wall": round(time.perf_counter() - t0, 4),
                "discovered_hypothesis": None, "memory": memory.summary() if memory is not None else None}
    m = dict(res.metrics)
    latent = list(m.get("discovered_latent_vars") or [])
    rule = getattr(res.model, "to_rule_json", lambda: {})()
    text = json.dumps(rule, default=str)
    import re
    used = any(re.search(r"(?<![A-Za-z0-9_])" + re.escape(str(v)) + r"(?![A-Za-z0-9_])", text) for v in latent)
    return {"id": eid, "kind": spec["kind"], "config": cfg, "timed_out": timed, "error": res.error,
            "validated_latent": bool(m.get("validated_latent_discovery") and latent and used),
            "latent_used": bool(used), "actions": int(m.get("real_action_executions", 0) or 0),
            "wall": round(time.perf_counter() - t0, 4), "cpu": round(time.process_time() - c0, 4),
            "discovered_hypothesis": m.get("discovered_hypothesis"),
            "failure_stage": m.get("failure_stage"),
            "trials": {"hypotheses": m.get("phase24_hypotheses_generated"),
                       "mutations": m.get("phase24_mutation_attempts"),
                       "composed_added": m.get("phase24_composed_added")},
            "memory": memory.summary() if memory is not None else None}


def copy_memory_file(method, path, tmp_path):
    if method == "A_empty":
        return None
    if Path(path).exists():
        shutil.copy2(path, tmp_path)
        fn = SimpleParameterCache if method == "B_cache" else PersistentMechanismMemory
        return fn(tmp_path, run_id=f"eval-{method}-{time.time_ns()}")
    # fresh empty memory; persist empty container for other processes if needed
    return None


def eval_checkpoint(method, cfg, memory_path, checkpoint, holdouts, eval_seed=2026, budget=100, timeout=2.0):
    # Preserve a frozen snapshot of the checkpoint memory; each held-out env gets its own
    # isolated copy so evaluation-time writes cannot contaminate subsequent held-out envs.
    base_stats = None; base_A = 0; base_B = 0
    if method != "A_empty":
        cls = SimpleParameterCache if method == "B_cache" else PersistentMechanismMemory
        base_mem = cls(memory_path, run_id=f"base-{method}-{checkpoint}") if Path(memory_path).exists() else None
        if base_mem is None:
            base_mem = cls(f"/tmp/p24_empty_{method}_{checkpoint}.json", run_id=f"base-{method}-{checkpoint}")
            base_mem.persist()
        base_stats = dict(base_mem.summary()["stats"])
        base_A = base_mem.summary()["memory_A_count"]; base_B = base_mem.summary()["memory_B_count"]
    spec_map = {s["id"]: s for s in holdouts}
    records = []
    eval_retrievals = eval_challenges = eval_applied = eval_accepted = eval_rejected = eval_revocations = eval_writes = 0
    eval_promotions = eval_adaptations = 0
    for i, spec in enumerate(holdouts):
        make = lambda eid, sm=spec_map: Q.SealedWorld(sm[eid])
        tmp_path = f"/tmp/p24_eval_{method}_{checkpoint}_{i}_{time.time_ns()}.json"
        mem = None
        if method != "A_empty":
            cls = SimpleParameterCache if method == "B_cache" else PersistentMechanismMemory
            if Path(memory_path).exists():
                shutil.copy2(memory_path, tmp_path)
                mem = cls(tmp_path, run_id=f"eval-{method}-{checkpoint}-{i}")
            else:
                mem = cls(tmp_path, run_id=f"eval-{method}-{checkpoint}-{i}")
                mem.persist()
        r = run_one(spec, cfg, budget, eval_seed, i, timeout=timeout, memory=mem, world_factory=make)
        records.append(r)
        if mem is not None:
            st = mem.summary()["stats"]
            eval_retrievals += st.get("retrievals", 0) - (base_stats.get("retrievals", 0) if base_stats else 0)
            eval_challenges += st.get("challenges", 0) - (base_stats.get("challenges", 0) if base_stats else 0)
            eval_applied += int(r.get("memory_applied", 0) or 0)
            eval_accepted += st.get("accepted", 0) - (base_stats.get("accepted", 0) if base_stats else 0)
            eval_rejected += st.get("rejected", 0) - (base_stats.get("rejected", 0) if base_stats else 0)
            eval_revocations += st.get("revocations", 0) - (base_stats.get("revocations", 0) if base_stats else 0)
            eval_promotions += st.get("promotions", 0) - (base_stats.get("promotions", 0) if base_stats else 0)
            eval_adaptations += st.get("adaptations", 0) - (base_stats.get("adaptations", 0) if base_stats else 0)
            eval_writes += st.get("writes", 0) - (base_stats.get("writes", 0) if base_stats else 0)
        try: os.remove(tmp_path)
        except OSError: pass
    agg = aggregate(records)
    failed_ids = [r["id"] for r in records if not r["strict1000_genuine"] and r["hidden_scope"]]
    mem_summary = None
    if method != "A_empty":
        cls = SimpleParameterCache if method == "B_cache" else PersistentMechanismMemory
        base_mem2 = cls(memory_path, run_id=f"base2-{method}-{checkpoint}") if Path(memory_path).exists() else None
        if base_mem2 is None:
            path0 = f"/tmp/p24_emptydisp_{method}_{checkpoint}.json"
            if os.path.exists(path0): os.remove(path0)
            base_mem2 = cls(path0, run_id="empty-disp"); base_mem2.persist()
        mem_summary = base_mem2.summary()
    return {"checkpoint": checkpoint, "method": method, "config": cfg, "aggregate": agg,
            "memory_before": {"stats": base_stats, "memory_A": base_A, "memory_B": base_B},
            "memory_summary": mem_summary, "memory_eval_isolated_deltas": {
                "retrievals_in_isolated_copies": eval_retrievals,
                "challenges_in_isolated_copies": eval_challenges,
                "applied": eval_applied, "accepted": eval_accepted, "rejected": eval_rejected,
                "revocations": eval_revocations, "promotions": eval_promotions,
                "adaptations": eval_adaptations, "writes": eval_writes},
            "failed_hidden_ids": failed_ids, "records": records}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="reports/phase24-mathematical-discovery/raw/curriculum_results.json")
    ap.add_argument("--memdir", default="reports/phase24-mathematical-discovery/raw/curriculum_memory")
    ap.add_argument("--budget", type=int, default=80)
    ap.add_argument("--eval_budget", type=int, default=100)
    ap.add_argument("--timeout", type=float, default=2.0)
    args = ap.parse_args()
    train = C.training_specs(); holdouts = C.holdout_specs()
    man = C.manifest()
    Path(args.memdir).mkdir(parents=True, exist_ok=True)
    methods = [("A_empty", "H"), ("B_cache", "H"), ("C_memory", "H"), ("D_memory_adversarial", "I")]
    checkpoints = [0, 10, 25, 50, 100]
    results = []; all_train = []
    t0 = time.perf_counter()
    for method, cfg in methods:
        mem_path = str(Path(args.memdir) / f"{method}.json")
        if Path(mem_path).exists():
            os.remove(mem_path)
        if method != "A_empty":
            initial_cls = SimpleParameterCache if method == "B_cache" else PersistentMechanismMemory
            m = initial_cls(mem_path, run_id=f"{method}-init"); m.persist()
        trained = 0
        for cp in checkpoints:
            # evaluate state at checkpoint BEFORE training the additional environments
            ev = eval_checkpoint(method, cfg, mem_path, cp, holdouts, budget=args.eval_budget, timeout=args.timeout)
            results.append(ev)
            print(f"CURR {method} cp={cp} heldout gen={ev['aggregate']['genuine80']}/{ev['aggregate']['hidden_n']} "
                  f"comp={ev['aggregate']['construction_success']}/{ev['aggregate']['n']} "
                  f"acc={ev['aggregate']['accuracy_pct']} hall={ev['aggregate']['hallucination_pct']} "
                  f"cov={ev['aggregate']['coverage_pct']} mem={ev['memory_summary']['stats'] if ev['memory_summary'] else None}", flush=True)
            if cp == 100:
                break
            target = 100 if cp == 50 else {0: 10, 10: 25, 25: 50}[cp]
            while trained < target:
                spec = train[trained]
                # instantiate fresh memory from disk every environment: persistence reload
                if method != "A_empty":
                    fn = SimpleParameterCache if method == "B_cache" else PersistentMechanismMemory
                    m = fn(mem_path, run_id=f"{method}-train-{trained}")
                else:
                    m = None
                tr = train_one(spec, cfg, args.budget, 2026 + trained * 37, m)
                tr["method"] = method; tr["train_index"] = trained
                all_train.append(tr)
                trained += 1
                if trained % 10 == 0:
                    print(f"TRAIN {method} {trained}/100 validated={sum(1 for x in all_train if x['method']==method and x.get('validated_latent'))} "
                          f"last_wall={tr['wall']} timeout={tr['timed_out']}", flush=True)
        # copy final training memory snapshot for preservation
        if method != "A_empty" and Path(mem_path).exists():
            snap = Path(args.memdir) / f"{method}_final_snapshot.json"
            shutil.copy2(mem_path, snap)
    payload = {"schema": "phase24_curriculum_v1", "manifest": man, "elapsed_seconds": round(time.perf_counter() - t0, 2),
               "budget": args.budget, "eval_budget": args.eval_budget, "methods": [m for m, _ in methods],
               "checkpoints": checkpoints, "evaluations": results, "training_records": all_train}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(payload, indent=1, default=str))
    print("WROTE", args.out, "elapsed", payload["elapsed_seconds"])


if __name__ == "__main__":
    main()
