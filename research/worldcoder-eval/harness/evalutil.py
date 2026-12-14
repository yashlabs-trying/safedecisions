"""Held-out query generation and sandboxed model evaluation."""
import random
from collections import Counter

from harness.bridge import BridgeEnv
from harness.sandbox import predict_queries
from environments.suite36 import MISSION, KEY_TYPES


def generate_queries(env, n, seed=0, include_invalid_prob=0.0):
    """Explore the environment and record held-out (state, action, next_state, reward, done) truth."""
    rng = random.Random(seed)
    env.reset(seed=env.seed)
    obs = env.observation()
    queries = []
    actions = list(env.actions)
    for i in range(n):
        if rng.random() < include_invalid_prob:
            a = "invalid(" + str(i) + ")"
        else:
            a = rng.choice(actions)
        out = env.step(a)
        queries.append({
            "state": obs, "action": a, "next_state": out.observation,
            "reward": out.reward, "done": out.done, "accepted": out.accepted, "log": out.log,
        })
        obs = out.observation
    return queries


def evaluate_queries(env, transit_code, reward_code, queries, timeout=45):
    """Evaluate frozen program in the OS sandbox and compare to independent truth."""
    req = [[q["state"], q["action"]] for q in queries]
    res = predict_queries(env.family, transit_code, reward_code, env.mission, req, timeout=timeout)
    preds = res.get("predictions") or []
    if len(preds) != len(queries):
        preds = preds + [{"ok": False, "error": res.get("error", "missing prediction")}] * (len(queries) - len(preds))
    rows = []
    counts = Counter()
    for q, p in zip(queries, preds):
        ok = bool(p.get("ok"))
        if ok:
            state_ok = (p.get("state") == q["next_state"])
            reward_ok = abs(float(p.get("reward", 0.0)) - float(q["reward"])) <= 1e-6
            done_ok = (bool(p.get("done")) == bool(q["done"]))
            correct = state_ok and reward_ok and done_ok
        else:
            state_ok = reward_ok = done_ok = correct = False
        rows.append({
            "ok": ok, "error": None if ok else p.get("error"),
            "pred_state": p.get("state"), "pred_reward": p.get("reward"), "pred_done": p.get("done"),
            "truth_state": q["next_state"], "truth_reward": q["reward"], "truth_done": q["done"],
            "state_ok": state_ok, "reward_ok": reward_ok, "done_ok": done_ok, "correct": correct,
        })
        counts["requested"] += 1
        if ok:
            counts["emitted"] += 1
            counts["accepted"] += 1
            if correct:
                counts["correct_accepted"] += 1
            else:
                counts["wrong_accepted"] += 1
                if not state_ok:
                    counts["state_wrong"] += 1
                if not reward_ok:
                    counts["reward_wrong"] += 1
                if not done_ok:
                    counts["done_wrong"] += 1
        else:
            counts["error"] += 1
            counts["detected_incorrect"] += 1
    counts["all_incorrect"] = counts["wrong_accepted"] + counts["error"]
    return {
        "ok": res.get("ok"), "error": res.get("error"),
        "sandbox": res.get("sandbox"),
        "counts": dict(counts),
        "rows": rows,
    }


def summarize_counts(counts):
    req = counts.get("requested", 0)
    emitted = counts.get("emitted", 0)
    acc = counts.get("accepted", 0)
    wrong = counts.get("wrong_accepted", 0)
    correct = counts.get("correct_accepted", 0)
    errs = counts.get("error", 0)
    all_inc = counts.get("all_incorrect", wrong + errs)
    from harness.common import wilson, pct
    return {
        "requested": req, "emitted": emitted, "accepted": acc,
        "correct_accepted": correct, "wrong_accepted": wrong, "error": errs,
        "acceptance_coverage_pct": pct(acc, req),
        "accepted_accuracy_pct": pct(correct, acc),
        "raw_hallucination_pct": pct(wrong, emitted),
        "silent_hallucination_pct": pct(wrong, acc),
        "detection_recall_pct": pct(errs, all_inc),
        "coverage_wilson": wilson(acc, req),
        "silent_wilson": wilson(wrong, acc),
        "state_wrong": counts.get("state_wrong", 0),
        "reward_wrong": counts.get("reward_wrong", 0),
        "done_wrong": counts.get("done_wrong", 0),
    }
