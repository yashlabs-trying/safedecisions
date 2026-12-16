"""Phase 31 sequential probe selection and per-action scoped approvals."""
from __future__ import annotations
import hashlib, json, time
from collections import Counter, defaultdict
from phase30.verifier import generate_challenges, _snapshots, _structure_score, _alt_disagreement
from phase30.candidates import freeze

def _evidence_action_counts(env):
    c = Counter(r["action"] for r in env.evidence())
    return c, max(1, sum(c.values()))

def _group_support(env, action):
    snaps, _ = _snapshots(env); ids = {}
    for s in snaps.values():
        ids.setdefault(s["node"], s)
    # number of reached snapshots whose last/current obs could support this action; grouped by obs
    by_obs = Counter()
    for s in snaps.values(): by_obs[s["obs"]] += 1
    return max(by_obs.values()) if by_obs else 1, len(snaps)

def _rank_sequential(env, challenges):
    """Sequential ranking: preserve Phase30's information-dense challenge order
    (disagreement/collision/structure per cost), with light action-coverage utility
    and a small penalty for repeated one-action pair probes."""
    counts, total = _evidence_action_counts(env)
    scored = []
    for c in challenges:
        suffix = c["suffix"]; a = suffix[0]; reason = c["reason"]
        freq = (counts.get(a, 0) + 1) / (total / 4.0 + 1.0)
        support, ns = _group_support(env, a)
        utility = 0.85 + 0.15 * min(1.5, freq) * (1.0 + 0.02 * min(support, 10))
        adj = c["score"] * utility
        if c["kind"] == "pair" and len(suffix) == 1:
            adj *= 0.90
        d = dict(c); d["utility"] = {"action": a, "action_frequency": round(freq, 4),
                                     "group_support_max": support, "snapshots": ns,
                                     "utility_multiplier": round(utility, 4), "adjusted_score": round(adj, 6)}
        scored.append((adj, d))
    scored.sort(key=lambda x: (-x[0], x[1]["estimated_cost"], x[1]["kind"], x[1]["history_a"], x[1]["history_b"] or (), x[1]["suffix"]))
    return [d for _, d in scored]

def _find_split_feature(snaps, history_a, history_b, suffix):
    # observable features that separate the two histories (used only after a witness mismatch)
    feats = {}
    feats["different_last_action"] = (history_a[-1] if history_a else None) != (history_b[-1] if history_b else None)
    fa = history_a[-2:] if len(history_a) >= 2 else history_a; fb = history_b[-2:] if len(history_b) >= 2 else history_b
    feats["different_last2"] = fa != fb
    feats["different_history_length"] = len(history_a) != len(history_b)
    feats["different_first_action"] = (history_a[0] if history_a else None) != (history_b[0] if history_b else None)
    return feats

def _execute_one(env, candidate, ch, remaining):
    suffix = ch["suffix"]; a0 = suffix[0]
    if ch["kind"] == "single":
        cost = env.path_cost(ch["node_a"], suffix)
        if cost <= 0 or cost > remaining: return {"status": "skip", "reason": "cost"}
        pred = candidate.trace(ch["history_a"], suffix)
        if pred is None: return {"status": "unsupported"}
        actual, new, _ = env.resolve_or_execute(ch["node_a"], suffix)
        entry = {"kind": "single", "history_a": list(ch["history_a"]), "history_b": None, "suffix": list(suffix),
                 "predicted_a": list(pred), "actual_a": list(actual), "new_actions": new,
                 "score": ch["score"], "utility": ch.get("utility", {}), "reason": ch["reason"]}
        if tuple(pred) != tuple(actual):
            step = next(i for i, (p, x) in enumerate(zip(pred, actual)) if p != x)
            ce = {"history": ch["history_a"], "suffix": suffix, "side": "A", "step": step,
                  "prefix_history": ch["history_a"] + suffix[:step], "next_action": suffix[step],
                  "predicted_value": pred[step], "observed_value": actual[step], "predicted": list(pred), "actual": list(actual)}
            return {"status": "refuted", "new_actions": new, "entry": entry, "counterexample": ce}
        return {"status": "passed", "new_actions": new, "entry": entry}
    # pair
    ca = env.path_cost(ch["node_a"], suffix); cb = env.path_cost(ch["node_b"], suffix)
    if ca + cb <= 0 or ca + cb > remaining: return {"status": "skip", "reason": "cost"}
    predA = candidate.trace(ch["history_a"], suffix); predB = candidate.trace(ch["history_b"], suffix)
    if predA is None or predB is None: return {"status": "unsupported"}
    actualA, newA, _ = env.resolve_or_execute(ch["node_a"], suffix)
    remaining -= newA
    mismatchA = tuple(predA) != tuple(actualA)
    entry = {"kind": "pair", "history_a": list(ch["history_a"]), "history_b": list(ch["history_b"]),
             "suffix": list(suffix), "predicted_a": list(predA), "actual_a": list(actualA),
             "new_actions_a": newA, "score": ch["score"], "utility": ch.get("utility", {}), "reason": ch["reason"]}
    if mismatchA:
        step = next(i for i, (p, x) in enumerate(zip(predA, actualA)) if p != x)
        ce = {"history": ch["history_a"], "suffix": suffix, "side": "A", "step": step,
              "prefix_history": ch["history_a"] + suffix[:step], "next_action": suffix[step],
              "predicted_value": predA[step], "observed_value": actualA[step], "predicted": list(predA), "actual": list(actualA)}
        return {"status": "refuted", "new_actions": newA, "entry": entry, "counterexample": ce}
    if cb > remaining:
        return {"status": "partial", "new_actions": newA, "entry": entry}
    actualB, newB, _ = env.resolve_or_execute(ch["node_b"], suffix)
    entry.update({"predicted_b": list(predB), "actual_b": list(actualB), "new_actions_b": newB})
    if tuple(predB) != tuple(actualB):
        step = next(i for i, (p, x) in enumerate(zip(predB, actualB)) if p != x)
        ce = {"history": ch["history_b"], "suffix": suffix, "side": "B", "step": step,
              "prefix_history": ch["history_b"] + suffix[:step], "next_action": suffix[step],
              "predicted_value": predB[step], "observed_value": actualB[step], "predicted": list(predB), "actual": list(actualB)}
        return {"status": "refuted", "new_actions": newA + newB, "entry": entry, "counterexample": ce}
    return {"status": "passed", "new_actions": newA + newB, "entry": entry}

def verify_sequential(env, candidate, alternatives, budget=16, max_rounds=16):
    """Sequential active challenge loop.

    A ranked challenge queue is generated from current evidence.  After every real
    result only one challenge is consumed; remaining challenges are re-ranked with
    updated action evidence and lazy path costs.  New challenges are regenerated
    from the enlarged ledger when the queue has no feasible item (never as an
    accidental infinite stream of cheap collision probes)."""
    actions_start = env.actions_used()
    remaining = budget; rounds = []; counter = None; passed = 0; all_agree = 0
    refuted = False; no_more = False
    seen_specs = set()
    queue = _rank_sequential(env, generate_challenges(env, candidate, alternatives, remaining))
    while remaining > 0 and len(rounds) < max_rounds:
        chosen = None
        for idx, ch in enumerate(queue):
            sig = (ch["kind"], tuple(ch["history_a"]), tuple(ch["history_b"] or ()), tuple(ch["suffix"]), ch["node_a"], ch["node_b"])
            if sig in seen_specs: continue
            suffix = ch["suffix"]
            cost = env.path_cost(ch["node_a"], suffix) + (env.path_cost(ch["node_b"], suffix) if ch["kind"] == "pair" else 0)
            if cost <= 0 or cost > remaining: continue
            if candidate.trace(ch["history_a"], suffix) is None: continue
            if ch["kind"] == "pair" and candidate.trace(ch["history_b"], suffix) is None: continue
            chosen = (idx, ch, sig); break
        if chosen is None:
            fresh = _rank_sequential(env, generate_challenges(env, candidate, alternatives, remaining))
            added = False
            for ch in fresh:
                sig = (ch["kind"], tuple(ch["history_a"]), tuple(ch["history_b"] or ()), tuple(ch["suffix"]), ch["node_a"], ch["node_b"])
                if sig in seen_specs: continue
                queue.append(ch); added = True
            if not added:
                no_more = True; break
            continue
        idx, chosen, sig = chosen
        seen_specs.add(sig)
        # remove chosen item from queue
        queue = queue[:idx] + queue[idx+1:]
        res = _execute_one(env, candidate, chosen, remaining)
        if res["status"] in ("skip", "unsupported"):
            continue
        new_actions = res["new_actions"]
        remaining = max(0, remaining - new_actions)
        round_log = {"round": len(rounds) + 1,
                     "probe": {k: chosen.get(k) for k in ("kind", "history_a", "history_b", "suffix", "score", "estimated_cost", "reason", "utility")},
                     "prediction_recorded_before_execution": True, "new_actions": new_actions,
                     "result": res["status"], "entry": res["entry"]}
        rounds.append(round_log)
        if chosen["reason"].get("all_agree_probe"): all_agree += 1
        passed += 1
        if res["status"] == "refuted":
            counter = res["counterexample"]; refuted = True
            snaps, _ = _snapshots(env)
            split = _find_split_feature(snaps, chosen["history_a"], chosen["history_b"], chosen["suffix"]) if chosen["kind"] == "pair" else {"single_history_witness": True}
            round_log["split_after_witness"] = {"features": split, "chosen_from_witness": True,
                "requires_additional_history_challenge_before_broader_approval": True,
                "broader_approval_granted": False}
            break
        if res["status"] == "partial":
            break
        # sequential adaptation: update utility ranking of remaining queue with new evidence (same queue items)
        if queue:
            counts, total = _evidence_action_counts(env)
            for ch in queue:
                a = ch["suffix"][0]
                freq = (counts.get(a, 0) + 1) / (total / 4.0 + 1.0)
                utility = 0.85 + 0.15 * min(1.5, freq)
                ch["utility"] = {"action": a, "action_frequency": round(freq, 4), "utility_multiplier": round(utility, 4)}
                ch["_seq_rank"] = ch["score"] * utility
            queue.sort(key=lambda c: (-c.get("_seq_rank", c["score"]), c["estimated_cost"], c["kind"], c["history_a"], c["history_b"] or (), c["suffix"]))
    actions_verify = env.actions_used() - actions_start
    if refuted: verdict = "REFUTED"
    elif passed > 0: verdict = "PASSED_TESTS"
    else: verdict = "UNKNOWN"
    return {"verdict": verdict, "policy": "sequential", "actions_verification": actions_verify,
            "actions_total": env.actions_used(), "rounds": rounds, "n_rounds": len(rounds),
            "challenges_executed": passed, "all_agree_probes_executed": all_agree,
            "counterexample": counter, "no_more_feasible": no_more,
            "probe_trace_digest": hashlib.sha256(json.dumps([r["probe"] for r in rounds], sort_keys=True, default=str).encode()).hexdigest()[:16]}
