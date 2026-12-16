"""Action-specific provisional claims with explicit groupings and executable gates."""
from __future__ import annotations
import hashlib, json
from collections import Counter, defaultdict
from phase30.candidates import freeze

def claim_run_id(env, initial_obs):
    payload = {"initial": initial_obs, "edges": env.evidence()}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:16]

def _key(kind, obs, history, state):
    if kind == "obs":
        return (obs,)
    if kind == "suffix1":
        return (obs, history[-1] if history else -1)
    if kind == "suffix2":
        return (obs, history[-2] if len(history) >= 2 else -1, history[-1] if history else -1)
    if kind == "state":
        return (freeze(state),)
    raise ValueError(kind)

def _security_key(kind, group_key, action):
    return (kind, group_key, action)

def build_claims(env, candidate, model_version, run_id, kinds=("state",), min_support=1, learning_edges=0):
    """Build per-action claims from candidate-matched real evidence.

    A claim covers histories sharing `group_key` and authorizes only the immediate
    output of one action, provided all evidence histories in the group agree on the
    candidate prediction and the observed output. Inconsistent groups are disputed
    (never approved)."""
    claims = []; disputed = set(); support = defaultdict(list)
    # collect matched evidence records per kind/key/action
    for rec in env.evidence():
        hb = rec["history_before"]; a = rec["action"]; obs_out = rec["output"]
        state_before = candidate.state_after(hb)
        pred = candidate.trace(hb, (a,))
        if pred is None or state_before is None or pred[0] != obs_out:
            continue
        obs_before = state_before[0]
        for kind in kinds:
            gk = _key(kind, obs_before, hb, state_before)
            support[(kind, gk, a)].append({"kind": kind, "group_key": gk, "action": a,
                "history": hb, "state_before": freeze(state_before),
                "predicted": int(pred[0]), "observed": int(obs_out),
                "source": "learning" if rec["child_node"] <= learning_edges else "verification",
                "model_version": model_version, "run_id": run_id})
    for (kind, gk, a), items in support.items():
        preds = {x["predicted"] for x in items}; obs = {x["observed"] for x in items}
        histories = {x["history"] for x in items}
        if len(preds) == 1 and len(obs) == 1 and preds == obs and len(histories) >= min_support:
            claims.append({"claim_id": hashlib.sha256(repr((model_version, run_id, kind, gk, a)).encode()).hexdigest()[:16],
                "candidate": {"version": model_version, "run_id": run_id}, "scope_kind": kind,
                "scope": {"group_kind": kind, "group_key": gk, "decision_rule": f"candidate_state.obs/past suffix keyed by {kind}; requires candidate predicted output == claim prediction"},
                "action": int(a), "prediction": int(next(iter(preds))),
                "evidence": items, "support_histories": len(histories),
                "counterexamples": [], "revocation_rule": "revoke if observed output for a covered history/action differs from prediction",
                "status": "SUPPORTED_TESTS"})
        else:
            disputed.add((kind, gk, a))
    return {"schema": "phase31_claims_v1", "claims": claims, "disputed": list(disputed),
            "by_key": { _security_key(c["scope_kind"], c["scope"]["group_key"], c["action"]): c for c in claims},
            "model_version": model_version, "run_id": run_id, "kinds": list(kinds), "min_support": min_support,
            "counts": {"claims": len(claims), "disputed": len(disputed), "by_kind": dict(Counter(c["scope_kind"] for c in claims))}}

def exact_claims(env, candidate, model_version, run_id, learning_edges=0):
    """Exact-history conservative reference: key is (full action history, action)."""
    claims = {}; records = []
    for rec in env.evidence():
        hb = rec["history_before"]; a = rec["action"]; obs = rec["output"]
        pred = candidate.trace(hb, (a,))
        if pred is not None and pred[0] == obs:
            k = (hb, a)
            claims[k] = {"claim_id": hashlib.sha256(repr((model_version, run_id, hb, a)).encode()).hexdigest()[:16],
                         "candidate": {"version": model_version, "run_id": run_id}, "scope_kind": "exact_history",
                         "scope": {"history": hb, "action": a}, "action": a, "prediction": int(obs),
                         "evidence": [{"history": hb, "action": a, "observed": int(obs),
                                       "source": "learning" if rec["child_node"] <= learning_edges else "verification"}]}
            records.append(claims[k])
    return {"by_key": claims, "claims": records, "counts": {"claims": len(records)}, "model_version": model_version, "run_id": run_id}

def rollout_claims(candidate, tape, claim_set, policy_kinds=("state",)):
    """Open-loop prediction gated by action-specific claims; each step needs its own claim."""
    if claim_set is None: return []
    by_key = claim_set["by_key"]
    state = candidate.initial_state; history = (); outputs = []
    for a in tape:
        obs = state[0]
        # candidate prediction for this action
        pred = candidate.trace(history, (a,))
        if pred is None: break
        value = pred[0]
        allowed = False
        for kind in policy_kinds:
            gk = _key(kind, obs, history, state)
            c = by_key.get(_security_key(kind, gk, a))
            if c is not None and c["prediction"] == value:
                allowed = True; break
        if not allowed: break
        try:
            out = candidate.model.step(state, candidate.labels[a])
            if out.error or not out.accepted: break
            state = tuple(out.state); outputs.append(state[0]); history = history + (a,)
        except Exception:
            break
    return outputs

def rollout_exact_claims(candidate, tape, claim_set):
    by_key = claim_set["by_key"]; state = candidate.initial_state; history = (); outputs = []
    for a in tape:
        c = by_key.get((history, a))
        if c is None: break
        try:
            out = candidate.model.step(state, candidate.labels[a])
            if out.error or not out.accepted: break
            if int(out.state[0]) != c["prediction"]: break
            state = tuple(out.state); outputs.append(state[0]); history = history + (a,)
        except Exception:
            break
    return outputs
