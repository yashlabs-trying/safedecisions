"""Independent verifier: challenge generation, execution, verdicts and scoped approvals."""
from __future__ import annotations
import itertools, time
from collections import defaultdict
from phase30.candidates import FrozenCandidate, DescriptorCandidate, freeze

FIXED_SUFFIX = (1, 3, 0, 2, 1, 3, 0, 2)  # public labels b,d,a,c,b,d,a,c

# ---------------- evidence helpers ----------------
def _snapshots(env):
    init_tok = env.initial()
    initial_obs = env.observe_state(init_tok)[0]
    snaps = {init_tok[0]: {"node": init_tok[0], "history": (), "obs": initial_obs}}
    for rec in env.evidence():
        snaps[rec["child_node"]] = {"node": rec["child_node"], "history": rec["history_after"], "obs": rec["output"]}
    return snaps, initial_obs

def _structure_score(suffix):
    if not suffix: return 0.0
    L = len(suffix)
    runs = []; cur = 1
    for i in range(1, L):
        if suffix[i] == suffix[i-1]: cur += 1
        else: runs.append(cur); cur = 1
    runs.append(cur)
    repetition = 1.0 if max(runs) >= 2 else 0.0
    alternation = 1.0 if L >= 2 and all(suffix[i] != suffix[i-1] for i in range(1, L)) else 0.0
    order = len(set(zip(suffix, suffix[1:]))) / (L - 1) if L > 1 else 0.0
    diversity = len(set(suffix)) / L
    reverse = 1.0 if L >= 3 and suffix != tuple(reversed(suffix)) and len(set(suffix)) > 1 else 0.0
    return 0.2 * repetition + 0.2 * alternation + 0.2 * order + 0.2 * diversity + 0.2 * reverse

def _select_collision_pairs(snaps, max_pairs=4):
    groups = defaultdict(list)
    for s in snaps.values(): groups[s["obs"]].append(s)
    pairs = []
    for obs, items in groups.items():
        uniq = {}
        for it in items:
            uniq.setdefault(it["history"], it)
        its = list(uniq.values())
        if len(its) < 2: continue
        # deterministic prioritization: diverse last action/length, then canonical ordering
        cand = []
        for i in range(len(its)):
            for j in range(i+1, len(its)):
                a, b = its[i], its[j]
                if a["history"] == b["history"]: continue
                la = a["history"][-1] if a["history"] else -1
                lb = b["history"][-1] if b["history"] else -1
                score = (int(la != lb), abs(len(a["history"]) - len(b["history"])), min(len(a["history"]), len(b["history"])))
                cand.append((score, a, b))
        cand.sort(key=lambda z: (-z[0][0], -z[0][1], -z[0][2], z[1]["history"], z[2]["history"]))
        pairs.extend([(a, b) for _, a, b in cand[:max_pairs]])
    pairs.sort(key=lambda ab: (ab[0]["history"], ab[1]["history"]))
    return pairs[:max_pairs]

def _make_pair_suffixes():
    s = []
    s += [(a,) for a in range(4)]
    s += [(a, b) for a in range(4) for b in range(4)]
    # all permutations of three distinct public actions (includes b,d,a)
    s += list(itertools.permutations(range(4), 3))
    # boundary/repetition patterns around a third action
    for a in range(4):
        for b in range(4):
            if a != b:
                s += [(a, a, b), (a, b, b)]
    # de-dup preserving order
    return list(dict.fromkeys(s))

def _make_initial_suffixes():
    s = []
    for L in (1, 2, 3):
        s += list(itertools.product(range(4), repeat=L))
    for a in range(4):
        for k in (4, 5, 8):
            s.append((a,) * k)
    for a in range(4):
        for b in range(4):
            if a != b:
                s.append((a, b, a, b, a, b))
    # reset/reverse order probes at four actions
    s += list(itertools.permutations(range(4), 4))
    return list(dict.fromkeys(s))

def _alt_disagreement(cand, alts, history, suffix):
    top = cand.trace(history, suffix)
    if top is None: return 0.0, top
    if not alts: return 0.0, top
    diff = 0
    for alt in alts:
        t = alt.trace(history, suffix)
        if t != top: diff += 1
    return diff / len(alts), top

def generate_challenges(env, candidate, alternatives, budget, *, max_initial=132, max_pair_suffixes=None):
    """Generate and rank candidate experiments before spending actions. No truth access."""
    snaps, _ = _snapshots(env)
    pairs = _select_collision_pairs(snaps, max_pairs=4)
    executed = {(r["parent_node"], r["action"]) for r in env.evidence()}
    pair_suffixes = [s for s in _make_pair_suffixes() if len(s) <= 4]
    init_suffixes = _make_initial_suffixes()
    challenges = []
    # collision / history-pair challenges
    for a, b in pairs:
        na, nb = a["node"], b["node"]
        ha, hb = a["history"], b["history"]
        for suffix in pair_suffixes:
            ca, cb = env.path_cost(na, suffix), env.path_cost(nb, suffix)
            cost = ca + cb
            if cost <= 0: continue
            dis_a, top_a = _alt_disagreement(candidate, alternatives, ha, suffix)
            dis_b, top_b = _alt_disagreement(candidate, alternatives, hb, suffix)
            if top_a is None or top_b is None: continue
            disagreement = (dis_a + dis_b) / 2.0
            collision = 0.5 if top_a == top_b else 0.25
            novelty = (int((na, suffix[0]) not in executed) + int((nb, suffix[0]) not in executed)) / 2.0
            structure = _structure_score(suffix)
            agree_bonus = 0.3 if disagreement == 0.0 else 0.0
            score = (3.0 * disagreement + 2.0 * collision + 1.2 * novelty + 0.4 * structure + agree_bonus) / cost
            challenges.append({
                "kind": "pair", "history_a": ha, "history_b": hb, "node_a": na, "node_b": nb,
                "suffix": suffix, "predicted_a": top_a, "predicted_b": top_b,
                "estimated_cost": cost, "score": round(score, 6),
                "reason": {"disagreement": round(disagreement, 4), "collision_same_prediction": bool(top_a == top_b),
                           "novel_first_actions": round(novelty, 3), "structure": round(structure, 4),
                           "all_agree_probe": bool(disagreement == 0.0), "collision_obs": a["obs"]}
            })
    # challenges from initial state (always include probes even when all candidates agree)
    h0 = ()
    for suffix in init_suffixes[:max_initial]:
        cost = env.path_cost(0, suffix)
        if cost <= 0: continue
        dis, top = _alt_disagreement(candidate, alternatives, h0, suffix)
        if top is None: continue
        novelty = 1.0 if (0, suffix[0]) not in executed else 0.0
        structure = _structure_score(suffix)
        agree_bonus = 0.3 if dis == 0.0 else 0.0
        score = (3.0 * dis + 0.9 * novelty + 0.4 * structure + agree_bonus) / cost
        challenges.append({
            "kind": "single", "history_a": h0, "history_b": None, "node_a": 0, "node_b": None,
            "suffix": suffix, "predicted_a": top, "predicted_b": None,
            "estimated_cost": cost, "score": round(score, 6),
            "reason": {"disagreement": round(dis, 4), "collision_same_prediction": False,
                       "novel_first_actions": round(novelty, 3), "structure": round(structure, 4),
                       "all_agree_probe": bool(dis == 0.0)}
        })
    challenges.sort(key=lambda c: (-c["score"], c["estimated_cost"], c["kind"], c["history_a"], c["history_b"] or (), c["suffix"]))
    return challenges

# ---------------- fixed original verifier ----------------
def _fixed_execute(env, start_node, suffix):
    tok = (start_node,); outputs = []; new = 0
    for a in suffix:
        tok, ok = env.try_step(tok, env.labels()[a])
        if not ok: raise RuntimeError("action rejected")
        outputs.append(env.observe_state(tok)[0]); new += 1
    return outputs, new

def verify_fixed(env, candidate, budget=16, fixed_suffix=FIXED_SUFFIX):
    """Original fixed verifier: same fixed 8-action sequence from two equal-observation histories."""
    snaps, _ = _snapshots(env)
    pairs = _select_collision_pairs(snaps, max_pairs=1)
    fallback = False
    if pairs:
        a, b = pairs[0]
    else:
        fallback = True
        nonroot = sorted([s for s in snaps.values() if s["node"] != 0], key=lambda s: (len(s["history"]), s["history"], s["node"]))
        a = snaps[0]; b = nonroot[0] if nonroot else a
    suffix = tuple(fixed_suffix[: max(0, min(len(fixed_suffix), budget // 2))]) if budget < 2 * len(fixed_suffix) else tuple(fixed_suffix)
    logs = []; actions_start = env.actions_used()
    remaining = budget
    pair_meta = {"history_a": a["history"], "history_b": b["history"], "node_a": a["node"],
                 "node_b": b["node"], "collision_obs": a["obs"] if a["obs"] == b["obs"] else None,
                 "same_observation": a["obs"] == b["obs"], "fallback": fallback,
                 "fixed_suffix": list(suffix), "cost": 2 * len(suffix)}
    predA = candidate.trace(a["history"], suffix)
    predB = candidate.trace(b["history"], suffix)
    logs.append({"event": "challenge_frozen", "history_a": list(a["history"]), "history_b": list(b["history"]),
                 "suffix": list(suffix), "predicted_a": predA, "predicted_b": predB, "reason": "fixed_equal_observation_history_pair",
                 "same_observation": pair_meta["same_observation"]})
    counter = None; tested = []
    for label, node, hist, pred in (("A", a["node"], a["history"], predA), ("B", b["node"], b["history"], predB)):
        if remaining <= 0 or len(suffix) > remaining: break
        try:
            actual, new = _fixed_execute(env, node, suffix)
        except Exception as exc:
            logs.append({"event": "execution_error", "side": label, "error": str(exc)}); break
        remaining -= new; logs.append({"event": "executed", "side": label, "history": list(hist), "suffix": list(suffix),
                                       "predicted": pred, "actual": actual, "new_actions": new})
        tested.append(label)
        if pred is not None and tuple(pred) != tuple(actual):
            step = next(i for i, (p, x) in enumerate(zip(pred, actual)) if p != x)
            counter = {"history": hist, "suffix": suffix, "side": label, "step": step,
                       "steps": list(range(step + 1)), "prefix_history": hist + suffix[:step],
                       "next_action": suffix[step], "predicted_value": pred[step], "observed_value": actual[step],
                       "predicted": list(pred), "actual": list(actual)}
            logs.append({"event": "mismatch", "counterexample": counter}); break
    actions_verify = env.actions_used() - actions_start
    if counter is not None:
        verdict = "REFUTED"
    elif len(tested) == 2 and predA is not None and predB is not None:
        # provisional pass; verified below that both sides completed the full suffix
        verdict = "PASSED_TESTS"
    else:
        verdict = "UNKNOWN"
    if verdict == "PASSED_TESTS":
        # verify both sides completed full suffix; execution logs store latest actual
        execs = [x for x in logs if x.get("event") == "executed"]
        if len(execs) != 2 or any(len(x["actual"]) != len(suffix) for x in execs):
            verdict = "UNKNOWN"
    return {"verdict": verdict, "policy": "fixed", "actions_verification": actions_verify,
            "actions_total": env.actions_used(), "logs": logs, "counterexample": counter,
            "pair": pair_meta, "challenges_executed": len([x for x in logs if x.get("event") == "executed"])}

# ---------------- adaptive verifier ----------------
def verify_adaptive(env, candidate, alternatives, budget=16, max_challenges=None):
    actions_start = env.actions_used()
    challenges = generate_challenges(env, candidate, alternatives, budget)
    logs = []; remaining = budget; passed = 0; counter = None; tested_nodes = set()
    for ch in challenges:
        if remaining <= 0: break
        suffix = ch["suffix"]
        if ch["kind"] == "single":
            cost = env.path_cost(ch["node_a"], suffix)
            if cost <= 0 or cost > remaining: continue
            pred = candidate.trace(ch["history_a"], suffix)
            if pred is None:
                logs.append({"event": "candidate_unsupported", "kind": "single", "history": list(ch["history_a"]), "suffix": list(suffix)})
                continue
            try:
                actual, new, _ = env.resolve_or_execute(ch["node_a"], suffix)
            except Exception as exc:
                logs.append({"event": "execution_error", "error": str(exc)}); break
            remaining -= new
            entry = {"event": "executed", "kind": "single", "history": list(ch["history_a"]), "suffix": list(suffix),
                     "predicted": list(pred), "actual": list(actual), "new_actions": new, "score": ch["score"],
                     "reason": ch["reason"]}
            logs.append(entry); passed += 1
            if tuple(pred) != tuple(actual):
                step = next(i for i, (p, x) in enumerate(zip(pred, actual)) if p != x)
                counter = {"history": ch["history_a"], "suffix": suffix, "side": "A", "step": step,
                           "prefix_history": ch["history_a"] + suffix[:step], "next_action": suffix[step],
                           "predicted_value": pred[step], "observed_value": actual[step],
                           "predicted": list(pred), "actual": list(actual)}
                logs.append({"event": "mismatch", "counterexample": counter}); break
        else:
            ca = env.path_cost(ch["node_a"], suffix); cb = env.path_cost(ch["node_b"], suffix)
            cost = ca + cb
            if cost <= 0 or cost > remaining: continue
            predA = candidate.trace(ch["history_a"], suffix); predB = candidate.trace(ch["history_b"], suffix)
            if predA is None or predB is None:
                logs.append({"event": "candidate_unsupported", "kind": "pair", "suffix": list(suffix)}); continue
            try:
                actualA, newA, _ = env.resolve_or_execute(ch["node_a"], suffix)
            except Exception as exc:
                logs.append({"event": "execution_error", "error": str(exc)}); break
            remaining -= newA
            mismatchA = tuple(predA) != tuple(actualA)
            entry = {"event": "executed", "kind": "pair", "history_a": list(ch["history_a"]), "history_b": list(ch["history_b"]),
                     "suffix": list(suffix), "predicted_a": list(predA), "actual_a": list(actualA),
                     "new_actions_a": newA, "score": ch["score"], "reason": ch["reason"]}
            if mismatchA:
                step = next(i for i, (p, x) in enumerate(zip(predA, actualA)) if p != x)
                counter = {"history": ch["history_a"], "suffix": suffix, "side": "A", "step": step,
                           "prefix_history": ch["history_a"] + suffix[:step], "next_action": suffix[step],
                           "predicted_value": predA[step], "observed_value": actualA[step],
                           "predicted": list(predA), "actual": list(actualA)}
                logs.append(entry); logs.append({"event": "mismatch", "counterexample": counter}); break
            actualB = None
            if remaining >= cb:
                try:
                    actualB, newB, _ = env.resolve_or_execute(ch["node_b"], suffix)
                except Exception as exc:
                    logs.append(entry); logs.append({"event": "execution_error", "error": str(exc)}); break
                remaining -= newB
                entry.update({"predicted_b": list(predB), "actual_b": list(actualB), "new_actions_b": newB})
            logs.append(entry); passed += 1
            mismatchB = actualB is not None and tuple(predB) != tuple(actualB)
            if mismatchB:
                step = next(i for i, (p, x) in enumerate(zip(predB, actualB)) if p != x)
                counter = {"history": ch["history_b"], "suffix": suffix, "side": "B", "step": step,
                           "prefix_history": ch["history_b"] + suffix[:step], "next_action": suffix[step],
                           "predicted_value": predB[step], "observed_value": actualB[step],
                           "predicted": list(predB), "actual": list(actualB)}
                logs.append({"event": "mismatch", "counterexample": counter}); break
        if max_challenges is not None and passed >= max_challenges: break
    actions_verify = env.actions_used() - actions_start
    if counter is not None:
        verdict = "REFUTED"
    elif passed > 0:
        verdict = "PASSED_TESTS"
    else:
        verdict = "UNKNOWN"
    return {"verdict": verdict, "policy": "adaptive", "actions_verification": actions_verify,
            "actions_total": env.actions_used(), "logs": logs, "counterexample": counter,
            "challenges_generated": len(challenges), "challenges_executed": passed,
            "challenge_head": [{k: c[k] for k in ("kind", "history_a", "history_b", "suffix", "score", "estimated_cost", "reason")} for c in challenges[:12]]}

# ---------------- approval scopes ----------------
def build_approvals(env, candidate, model_version, learning_edges):
    exact = {}; generalized = {}; records = []
    for rec in env.evidence():
        hb = rec["history_before"]; a = rec["action"]; obs = rec["output"]
        state_before = candidate.state_after(hb)
        pred = candidate.trace(hb, (a,))
        if pred is None or state_before is None: continue
        if pred[0] == obs:
            exact[(hb, a)] = obs
            generalized[(freeze(state_before), a)] = obs
            records.append({"history_before": hb, "action": a, "output": obs,
                            "source": "learning" if rec["child_node"] <= learning_edges else "verification",
                            "model_version": model_version})
    return {"exact": exact, "generalized": generalized, "records": records,
            "model_version": model_version,
            "counts": {"exact": len(exact), "generalized": len(generalized),
                       "learning_edges": sum(1 for r in records if r["source"] == "learning"),
                       "verification_edges": sum(1 for r in records if r["source"] == "verification")}}

def rollout_scoped(candidate, tape_actions, approvals, scope):
    return candidate.rollout_scoped(tape_actions, approvals["exact"] if scope == "exact" else approvals["generalized"], scope)
