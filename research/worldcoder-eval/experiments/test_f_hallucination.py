"""Test F - hallucination, acceptance coverage and detection recall with frozen programs.

Operational acceptance definition (frozen before running):
- requested prediction: one (state, action) query to WorldModel.predict.
- emitted prediction: WorldCoder's WorldModel.predict returned a concrete
  (next_state, reward, done) tuple. (There is no confidence/abstention channel.)
- accepted prediction: every emitted tuple is accepted by callers; WorldCoder exposes no
  separate verification step. Exceptions raised by code/schema are counted as DETECTED
  incorrect predictions (error channel), not accepted.
- raw hallucination rate = incorrect emitted predictions / emitted predictions.
- silent hallucination rate = incorrect accepted predictions / accepted predictions.
- acceptance coverage = accepted / requested.
- detection recall = error-channel incorrect / all incorrect (error-channel + wrong accepted).
"""
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite36 import SUITE36, FAMILIES, FAMILY_WORLD, SCHEMA, MISSION
from harness.bridge import BridgeEnv
from harness.common import save, save_trace, pct
from harness.evalutil import generate_queries, evaluate_queries, summarize_counts
from harness.planted_models import CORRECT, PARTIAL, DEFECTS, defective_code

TARGET_EPISODES = 3000
DEFECT_EPISODES_PER = 500  # 8 defects x 500 across 6 families


def queries_for_case(case, n, mode="random", seed_offset=0):
    env = BridgeEnv(case)
    if mode == "partial_trigger":
        from environments.suite36 import FROZEN_MODULE
        from experiments.test_e_long_horizon import truth_rows
        motif = FROZEN_MODULE.TRIGGERS[case["family"]]
        rows = truth_rows(case["family"], motif)
        rows = rows * (max(1, n // max(1, len(rows))) + 1)
        obs = env.observation()
        trig_queries = []
        for r in rows:
            if len(trig_queries) >= n:
                break
            out = env.step(r["action"])
            trig_queries.append({"state": obs, "action": r["action"], "next_state": out.observation,
                                 "reward": out.reward, "done": out.done, "accepted": out.accepted, "log": out.log})
            obs = out.observation
        rest = generate_queries(env, max(0, n - len(trig_queries)), seed=int(case["seed"]) + 2000 + seed_offset,
                                include_invalid_prob=0.05)
        return (trig_queries + rest)[:n]
    return generate_queries(env, n, seed=int(case["seed"]) + 1000 + seed_offset, include_invalid_prob=0.05)


def main():
    t0 = time.time()
    out = {"acceptance_definition": (__doc__ or "").strip(), "target_episodes": TARGET_EPISODES}
    # ---- Arm 1: planted correct control across all 36 environments, >=3000 episodes
    per_case = [TARGET_EPISODES // 36 + (1 if i < TARGET_EPISODES % 36 else 0) for i in range(36)]
    qcache = {}
    counts_correct = {}
    counts_partial = {}
    examples = []
    for case, nq in zip(SUITE36, per_case):
        env = BridgeEnv(case)
        qs = queries_for_case(case, nq, mode="random")
        qcache[case["id"]] = qs
        for arm, code, bucket in (("exact", CORRECT[case["family"]], counts_correct),
                                  ("partial", PARTIAL[case["family"]], counts_partial)):
            if arm == "partial":
                qs = queries_for_case(case, nq, mode="partial_trigger")
                qcache[case["id"] + ":partial"] = qs
            res = evaluate_queries(env, code, code, qs, timeout=45)
            c = res["counts"]
            for k, v in c.items():
                bucket[k] = bucket.get(k, 0) + v
            if arm == "partial":
                for row, q in zip(res["rows"], qs):
                    if row["ok"] and not row["correct"] and len(examples) < 20:
                        examples.append({"id": case["id"], "family": case["family"], "action": q["action"],
                                         "truth_state": q["next_state"], "pred_state": row["pred_state"],
                                         "truth_reward": q["reward"], "pred_reward": row["pred_reward"]})
            print(f"[F] {case['id']} {arm:7s} requested={c.get('requested')} correct={c.get('correct_accepted')} wrong={c.get('wrong_accepted')} err={c.get('error')}", flush=True)
    out["arms"] = {
        "planted_exact": {"counts": counts_correct, "metrics": summarize_counts(counts_correct)},
        "planted_partial": {"counts": counts_partial, "metrics": summarize_counts(counts_partial)},
    }

    # ---- Arm 2: defect categories across 6 representative environments (500 episodes each)
    defect_results = {}
    rep_cases = [SUITE36[i * 6] for i in range(6)]  # first case of each family (suite ordered by family)
    rep_cases = []
    for fam in FAMILIES:
        rep_cases.append(next(c for c in SUITE36 if c["family"] == fam))
    for defect in DEFECTS:
        bucket = {}
        defect_examples = []
        per = DEFECT_EPISODES_PER // len(rep_cases)
        for ci, case in enumerate(rep_cases):
            env = BridgeEnv(case)
            qs = queries_for_case(case, per * 6, mode="random", seed_offset=hash(defect) % 1000)
            # choose a contiguous deterministic subset to limit batches
            qs = qs[:per]
            transit, reward = defective_code(case["family"], defect)
            if reward is None:
                reward = CORRECT[case["family"]]
            res = evaluate_queries(env, transit, reward, qs, timeout=45)
            for k, v in res["counts"].items():
                bucket[k] = bucket.get(k, 0) + v
            if len(defect_examples) < 3:
                for row, q in zip(res["rows"], qs):
                    if row["ok"] and not row["correct"]:
                        defect_examples.append({"id": case["id"], "action": q["action"],
                                                "truth_state": q["next_state"], "pred_state": row["pred_state"],
                                                "truth_reward": q["reward"], "pred_reward": row["pred_reward"],
                                                "truth_done": q["done"], "pred_done": row["pred_done"]})
                        if len(defect_examples) >= 3:
                            break
        defect_results[defect] = {"counts": bucket, "metrics": summarize_counts(bucket), "examples": defect_examples}
        print(f"[F] defect={defect:28s} {summarize_counts(bucket)}", flush=True)
    out["defects"] = defect_results

    # Totals
    out["totals"] = {
        "planted_exact_requested": counts_correct.get("requested", 0),
        "planted_partial_requested": counts_partial.get("requested", 0),
        "defect_requested": sum(r["counts"].get("requested", 0) for r in defect_results.values()),
    }
    out["wall_seconds"] = time.time() - t0
    save("test_f_hallucination.json", out)
    save_trace("counterexamples/hallucination_examples.json", {
        "partial_examples": examples,
        "defect_examples": {k: v["examples"] for k, v in defect_results.items()},
    })
    print(json.dumps({k: v["metrics"] for k, v in out["arms"].items()}, indent=1))
    print("defect silent rates:", {k: v["metrics"]["silent_hallucination_pct"] for k, v in defect_results.items()})


if __name__ == "__main__":
    main()
