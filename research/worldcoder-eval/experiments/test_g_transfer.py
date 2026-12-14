"""Test G - knowledge transfer and adaptation across environmental changes.

Deterministic measurement over 36 source->target pairs (6 transformation types x 6 seeds):
A scratch reference (no prior + target-correct ceiling), B reuse whole model, C reuse
individual functions (transition/reward), D intentionally invalid prior, E validated
transfer extension using targeted probes before accepting a transferred model.
"""
import difflib
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.transfer_suite import make_cases, TYPES
from harness.common import save, save_trace, pct, stats
from harness.sandbox import predict_queries_generic


def roll_queries(case, which, n, seed):
    rng = random.Random(seed)
    init = dict(case["init_" + which])
    actions = case["actions_" + which]
    step = case["step_" + which]
    reward = case["reward_" + which]
    state = init
    qs = []
    for i in range(n):
        a = rng.choice(actions)
        nxt = step(state, a)
        qs.append({"state": state, "action": a, "next_state": nxt, "reward": reward(nxt), "done": False})
        state = nxt
    return qs


def eval_code(case, which, transit, reward, queries, timeout=30):
    actions = case["actions_" + which]
    res = predict_queries_generic(case["id"], case["schema"], case["key_types"], actions,
                                  transit, reward, case["mission"], [[q["state"], q["action"]] for q in queries],
                                  timeout=timeout)
    preds = res.get("predictions") or []
    if len(preds) != len(queries):
        preds = preds + [{"ok": False, "error": res.get("error", "missing")}] * (len(queries) - len(preds))
    counts = {"requested": len(queries), "emitted": 0, "correct": 0, "wrong": 0, "error": 0,
              "state_wrong": 0, "reward_wrong": 0}
    for q, p in zip(queries, preds):
        if p.get("ok"):
            counts["emitted"] += 1
            ok = (p["state"] == q["next_state"] and abs(p["reward"] - q["reward"]) <= 1e-6
                  and bool(p["done"]) == bool(q["done"]))
            if ok:
                counts["correct"] += 1
            else:
                counts["wrong"] += 1
                if p["state"] != q["next_state"]:
                    counts["state_wrong"] += 1
                if abs(p["reward"] - q["reward"]) > 1e-6:
                    counts["reward_wrong"] += 1
        else:
            counts["error"] += 1
    return counts, preds


def split_code(code):
    # split reward_func into separate reward code string
    idx = code.find("def reward_func")
    return code[:idx].strip() + "\n", code[idx:].strip() + "\n"


def probe_stream(case, n=10, seed=0):
    """Target validation probes: deterministic random walk plus repeated/boundary bursts."""
    rng = random.Random(seed)
    state = dict(case["init_tgt"])
    actions = case["actions_tgt"]
    step = case["step_tgt"]
    reward = case["reward_tgt"]
    qs = []
    # initial burst repeats each action to exercise boundary effects
    for a in actions:
        for _ in range(2):
            nxt = step(state, a)
            qs.append({"state": state, "action": a, "next_state": nxt, "reward": reward(nxt), "done": False})
            state = nxt
            if len(qs) >= n:
                return qs
    while len(qs) < n:
        a = rng.choice(actions)
        nxt = step(state, a)
        qs.append({"state": state, "action": a, "next_state": nxt, "reward": reward(nxt), "done": False})
        state = nxt
    return qs


def main():
    t0 = time.time()
    cases = make_cases()
    records = []
    by_type = {t: {"cases": 0, "reuse_correct": 0, "reuse_emitted": 0, "reuse_wrong": 0,
                   "reuse_reward_only_correct": 0, "reuse_reward_only_emitted": 0,
                   "reuse_transition_only_correct": 0, "reuse_transition_only_emitted": 0,
                   "invalid_correct": 0, "invalid_emitted": 0, "invalid_wrong": 0,
                   "validation_detected_reuse": 0, "validation_detected_invalid": 0,
                   "validation_false_accept_reuse": 0, "validation_false_accept_invalid": 0,
                   "validation_probe_cost": [], "first_mismatch_probe_index": [],
                   "scratch_correct": 0, "scratch_emitted": 0,
                   "code_similarity": []} for t in TYPES}
    summary_codes = {}
    for ci, case in enumerate(cases):
        t = case["transfer_type"]
        bt = by_type[t]
        bt["cases"] += 1
        tgt_queries = roll_queries(case, "tgt", 200, int(case["seed"]) + 99)
        src_queries = roll_queries(case, "src", 100, int(case["seed"]) + 11)
        # sanity: source code fits source
        src_counts, _ = eval_code(case, "src", *split_code(case["code_src"]), src_queries)
        # target correct ceiling
        tgt_t, tgt_r = split_code(case["code_tgt"])
        scratch_counts, _ = eval_code(case, "tgt", tgt_t, tgt_r, tgt_queries)
        bt["scratch_correct"] += scratch_counts["correct"]
        bt["scratch_emitted"] += scratch_counts["emitted"]
        # source model split
        s_t, s_r = split_code(case["code_src"])
        # B whole model reuse
        c_reuse, _ = eval_code(case, "tgt", s_t, s_r, tgt_queries)
        bt["reuse_correct"] += c_reuse["correct"]
        bt["reuse_emitted"] += c_reuse["emitted"]
        bt["reuse_wrong"] += c_reuse["wrong"]
        # C individual function reuse
        c_t_only, _ = eval_code(case, "tgt", s_t, tgt_r, tgt_queries)
        c_r_only, _ = eval_code(case, "tgt", tgt_t, s_r, tgt_queries)
        bt["reuse_transition_only_correct"] += c_t_only["correct"]
        bt["reuse_transition_only_emitted"] += c_t_only["emitted"]
        bt["reuse_reward_only_correct"] += c_r_only["correct"]
        bt["reuse_reward_only_emitted"] += c_r_only["emitted"]
        # D invalid prior
        inv_t, inv_r = split_code(case["code_invalid"])
        c_inv, _ = eval_code(case, "tgt", inv_t, inv_r, tgt_queries)
        bt["invalid_correct"] += c_inv["correct"]
        bt["invalid_emitted"] += c_inv["emitted"]
        bt["invalid_wrong"] += c_inv["wrong"]
        # E validated transfer extension: 10 probes on target before accepting candidate
        probes = probe_stream(case, 10, int(case["seed"]) + 5)
        def validate(transit, reward):
            counts, preds = eval_code(case, "tgt", transit, reward, probes)
            first_bad = None
            for i, (q, p) in enumerate(zip(probes, preds)):
                ok = p.get("ok") and p["state"] == q["next_state"] and abs(p["reward"] - q["reward"]) <= 1e-6 and bool(p["done"]) == bool(q["done"])
                if not ok:
                    first_bad = i + 1
                    break
            return first_bad, counts
        bad_reuse, _ = validate(s_t, s_r)
        bad_inv, _ = validate(inv_t, inv_r)
        if bad_reuse:
            bt["validation_detected_reuse"] += 1
            bt["first_mismatch_probe_index"].append(bad_reuse)
        else:
            bt["validation_false_accept_reuse"] += 1
        if bad_inv:
            bt["validation_detected_invalid"] += 1
        else:
            bt["validation_false_accept_invalid"] += 1
        bt["validation_probe_cost"].append(len(probes))
        # code reuse similarity
        sim = difflib.SequenceMatcher(None, case["code_src"], case["code_tgt"]).ratio()
        bt["code_similarity"].append(sim)
        rec = {
            "id": case["id"], "type": t, "seed": case["seed"],
            "source_fit_correct": src_counts["correct"], "source_fit_requested": src_counts["requested"],
            "scratch_target_correct_pct": pct(scratch_counts["correct"], scratch_counts["requested"]),
            "reuse_model": {"counts": c_reuse, "accuracy_pct_of_emitted": pct(c_reuse["correct"], c_reuse["emitted"]),
                            "accepted_wrong_pct": pct(c_reuse["wrong"], c_reuse["emitted"])},
            "reuse_transition_only": {"counts": c_t_only, "accuracy_pct": pct(c_t_only["correct"], c_t_only["emitted"])},
            "reuse_reward_only": {"counts": c_r_only, "accuracy_pct": pct(c_r_only["correct"], c_r_only["emitted"])},
            "invalid_prior": {"counts": c_inv, "accuracy_pct": pct(c_inv["correct"], c_inv["emitted"])},
            "validated_extension": {"reuse_first_mismatch_probe": bad_reuse,
                                    "invalid_first_mismatch_probe": bad_inv,
                                    "probes_used": len(probes),
                                    "reuse_accepted_invalid": bad_reuse is None,
                                    "invalid_accepted_invalid": bad_inv is None},
        }
        records.append(rec)
        if ci % 6 == 0:
            print(f"[G] {case['id']} {t:22s} reuse_acc={rec['reuse_model']['accuracy_pct_of_emitted']} invalid_acc={rec['invalid_prior']['accuracy_pct']} valid_detect={bad_reuse}", flush=True)
    summary = {}
    for t, bt in by_type.items():
        n = bt["cases"]
        summary[t] = {
            "cases": n,
            "scratch_target_accuracy_pct": pct(bt["scratch_correct"], bt["scratch_emitted"]),
            "reuse_zero_shot_accuracy_pct": pct(bt["reuse_correct"], bt["reuse_emitted"]),
            "reuse_zero_shot_wrong_accepted_pct": pct(bt["reuse_wrong"], bt["reuse_emitted"]),
            "reuse_transition_only_accuracy_pct": pct(bt["reuse_transition_only_correct"], bt["reuse_transition_only_emitted"]),
            "reuse_reward_only_accuracy_pct": pct(bt["reuse_reward_only_correct"], bt["reuse_reward_only_emitted"]),
            "invalid_prior_accuracy_pct": pct(bt["invalid_correct"], bt["invalid_emitted"]),
            "invalid_prior_wrong_accepted_pct": pct(bt["invalid_wrong"], bt["invalid_emitted"]),
            "validation_detection_rate_reuse_pct": pct(bt["validation_detected_reuse"], n),
            "validation_false_accept_rate_reuse_pct": pct(bt["validation_false_accept_reuse"], n),
            "validation_detection_rate_invalid_pct": pct(bt["validation_detected_invalid"], n),
            "validation_false_accept_rate_invalid_pct": pct(bt["validation_false_accept_invalid"], n),
            "validation_probe_cost": stats(bt["validation_probe_cost"]),
            "first_mismatch_probe_index": stats(bt["first_mismatch_probe_index"]),
            "code_similarity_mean": sum(bt["code_similarity"]) / n,
        }
    out = {"summary": summary, "types": TYPES, "cases": len(cases),
           "decision": "All transformation types change semantics; reuse without validation is silent negative transfer. Validation extension is labelled experimental.",
           "wall_seconds": time.time() - t0}
    save("test_g_transfer.json", {"summary": out, "records": records})
    save_trace("counterexamples/transfer_mismatches.json", records[:12])
    print(json.dumps({t: {k: (round(v, 2) if isinstance(v, (int, float)) and v is not None else v) for k, v in s.items() if k in ("scratch_target_accuracy_pct", "reuse_zero_shot_accuracy_pct", "reuse_zero_shot_wrong_accepted_pct", "invalid_prior_accuracy_pct", "validation_detection_rate_reuse_pct", "validation_false_accept_rate_reuse_pct")} for t, s in summary.items()}, indent=1))


if __name__ == "__main__":
    main()
