"""Fast, bounded latent-candidate fitting for Phase 22 (no frozen file changes)."""
from __future__ import annotations
from typing import Any, Dict, List, Tuple
from phase17 import expr as E
from phase17.model import ActionRule
from phase17.learner import synthesize_expression
from phase21.engine import (_types_for, _hypothesis_consistent, _fast_bool_expr,
                            _assemble_model, _outcome_same, _env)


def _cap_examples(ex: List[Tuple[Dict[str, Any], Any]], limit: int = 72):
    if len(ex) <= limit:
        return ex
    step = max(1, len(ex) // limit)
    out = ex[::step][:limit]
    # always include last examples for boundary coverage
    for x in ex[-min(8, len(ex)):]:
        if x not in out:
            out.append(x)
    return out[:limit]


def fit_latent_candidate_fast(hyp, nodes, transitions, labels, initial_obs, env_id,
                              max_depth: int = 3, precomputed_lat=None):
    n_obs = len(initial_obs)
    obs_names = [f"v{i}" for i in range(n_obs)]
    obs_types = _types_for(initial_obs, transitions, n_obs)
    if obs_types is None:
        return None, "unsupported_observation_type"
    lat = precomputed_lat
    if lat is None:
        lat, reason = _hypothesis_consistent(hyp, nodes, transitions, obs_names)
        if lat is None:
            return None, reason
    all_names = obs_names + list(hyp.var_names)
    all_types = dict(obs_types); all_types.update(hyp.var_types)
    initial_full = tuple(initial_obs) + tuple(hyp.initial)
    actions: Dict[str, ActionRule] = {}
    statuses: Dict[str, str] = {}; reasons: Dict[str, str] = {}; unresolved: List[str] = []
    for label in labels:
        recs = [t for t in transitions if t.action == label]
        if not recs:
            upd = hyp.updates.get(label, tuple(E.Var(n) for n in hyp.var_names))
            effects = {n: upd[i] for i, n in enumerate(hyp.var_names)
                       if E.render(upd[i]) != E.render(E.Var(n))}
            actions[label] = ActionRule(label=label, precondition=E.const(True), effects=effects, status="UNKNOWN")
            statuses[label] = "INSUFFICIENT"; reasons[label] = "no_observations_for_action"; continue
        pre_ex = []; pre_seen = set(); accepted_recs = []; accepted_seen = set()
        for t in recs:
            bfull = tuple(t.before_obs) + tuple(lat[t.node_id])
            key = (bfull, bool(t.accepted))
            if key not in pre_seen:
                pre_seen.add(key); pre_ex.append((_env(all_names, bfull), bool(t.accepted)))
            if t.accepted:
                akey = bfull + (t.after_obs,)
                if akey not in accepted_seen:
                    accepted_seen.add(akey); accepted_recs.append((t, bfull))
        pre_expr = _fast_bool_expr(all_names, all_types, pre_ex)
        if pre_expr is None:
            return None, f"precondition_fit_failed:{label}:outside_simple_boolean_class"
        effects: Dict[str, Any] = {}
        upd = hyp.updates.get(label, tuple(E.Var(n) for n in hyp.var_names))
        for i, hn in enumerate(hyp.var_names):
            if E.render(upd[i]) != E.render(E.Var(hn)):
                effects[hn] = upd[i]
        for i, name in enumerate(obs_names):
            changed = any(t.after_obs[i] != t.before_obs[i] for t, _ in accepted_recs)
            if not changed:
                continue
            ex = []; ex_seen = set()
            for t, bfull in accepted_recs:
                key = (bfull, t.after_obs[i])
                if key in ex_seen: continue
                ex_seen.add(key); ex.append((_env(all_names, bfull), t.after_obs[i]))
            ex = _cap_examples(ex, 72)
            ef = synthesize_expression(all_names, all_types, ex, obs_types[name],
                                       max_depth=min(1, max_depth), max_candidates=1)
            if not ef.fitted:
                return None, f"effect_fit_failed:{label}:{name}:{ef.reason}"
            effects[name] = ef.expr
        rule = ActionRule(label=label, precondition=pre_expr, effects=effects,
                          status="SUPPORTED_WITHIN_SCOPE",
                          applicability={"observed_states": len({t.before_obs for t in recs})},
                          validation_scope={"evidence_records": len(recs), "accepted": len(accepted_recs)})
        actions[label] = rule; statuses[label] = "SURVIVED"; reasons[label] = "consistent_with_observed_evidence"
    model = _assemble_model(env_id, all_names, all_types, initial_full, actions,
                            status="SUPPORTED_WITHIN_SCOPE" if all(s == "SURVIVED" for s in statuses.values()) else "UNKNOWN",
                            unresolved=unresolved,
                            metadata={"latent_vars": list(hyp.var_names), "hypothesis": hyp.name,
                                      "hypothesis_params": hyp.params})
    for t in transitions:
        bfull = tuple(t.before_obs) + tuple(lat[t.node_id])
        afull = tuple(t.after_obs) + tuple(lat[t.child_id])
        try:
            out = model.step(bfull, t.action)
        except Exception as exc:
            return None, f"model_step_exception:{type(exc).__name__}:{exc}"
        if not _outcome_same(out, t.accepted, afull, t.reward, t.terminated, t.invariants):
            return None, "model_does_not_fit_augmented_evidence"
    return (model, statuses, reasons, lat), None
