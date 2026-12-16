"""Phase 24 mathematical mechanism synthesis.

A bounded enumerative + constraint-guided expression synthesizer over the
primitive vocabulary (add, sub, mul, integer div, mod, comparisons, boolean
logic, conditionals, min/max, clipped affine transforms). Includes a fallback
to Phase 23's conditional-affine fitter and exact verification against all
augmented transitions.
"""
from __future__ import annotations
import itertools
from typing import Any, Dict, List, Optional, Sequence, Tuple

from phase17 import expr as E
from phase17.learner import synthesize_expression
from phase17.model import ActionRule
from phase21.engine import (_types_for, _hypothesis_consistent, _fast_bool_expr,
                            _assemble_model, _outcome_same, _env)
from phase23.fast_fit2 import fit_latent_candidate_fast2, _fit_effect, _dedup_examples


def _numeric_terms(var_names, var_types, envs, ys):
    numeric = [v for v in var_names if var_types.get(v) in ("int", "real")]
    bools = [v for v in var_names if var_types.get(v) == "bool"]
    vals = set(v for v in ys if isinstance(v, (int, float)) and not isinstance(v, bool))
    for e in envs:
        for v in numeric:
            x = e.get(v)
            if isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) <= 1000:
                vals.add(x)
    vals.update({0, 1, -1, 2, 3, 4, 5, 6, 7, 8})
    vals = sorted((v for v in vals if isinstance(v, (int, float)) and abs(v) <= 1000), key=lambda x: (abs(x), x))[:16]
    terms = []
    def add(x):
        r = E.render(x); seen.add(r); terms.append(x)
    seen = set()
    for c in vals: add(E.const(c))
    for v in numeric:
        x = E.Var(v)
        add(x)
        for c in (1, 2, 3, 4, 5, 6):
            add(E.Op("add", x, E.const(c)))
            add(E.Op("sub", x, E.const(c)))
            add(E.Op("sub", E.const(c), x))
            add(E.Op("mul", x, E.const(c)))
        for c in (2, 3, 4, 5, 6, 8):
            add(E.If(E.Op("ge", x, E.const(c)), E.const(c), x))
            add(E.If(E.Op("le", x, E.const(c)), E.const(c), x))
            add(E.Op("mod", x, E.const(c)))
            add(E.Op("div", x, E.const(c)))
    for b in bools:
        add(E.If(E.Var(b), E.const(1), E.const(0)))
        add(E.If(E.Op("not", E.Var(b)), E.const(1), E.const(0)))
    for a, b in itertools.combinations(numeric, 2):
        add(E.Op("add", E.Var(a), E.Var(b)))
        add(E.Op("sub", E.Var(a), E.Var(b)))
        add(E.Op("sub", E.Var(b), E.Var(a)))
        add(E.Op("mul", E.Var(a), E.Var(b)))
    return terms


def _fit_effect24(var_names, var_types, examples, target_type, max_depth: int = 2):
    examples = _dedup_examples(var_names, examples)
    if not examples:
        return None
    # Phase23 conditional-affine first (bounded, fast)
    try:
        fit = _fit_effect(var_names, var_types, examples, target_type)
        if fit is not None:
            return fit
    except Exception:
        pass
    if len(examples) > 64:
        step = max(1, len(examples) // 64)
        examples = examples[::step][:64] + examples[-6:]
    # Extended primitive/CEGIS fallback using the general expression enumerator
    # (only for compact variable sets; wide latent hypotheses use bounded conditional-affine)
    if len(var_names) <= 4 and len(examples) <= 32:
        try:
            fit = synthesize_expression(var_names, var_types, examples, target_type,
                                        max_depth=1, max_candidates=1)
            if fit.fitted:
                return fit
        except Exception:
            pass
    return None


def fit_latent_candidate24(hyp, nodes, transitions, labels, initial_obs, env_id,
                           max_depth: int = 4, precomputed_lat=None):
    if str(getattr(hyp, "family", "")).startswith("psr_") and len(hyp.var_names) > 1:
        from phase22.fast_fit import fit_latent_candidate_fast
        return fit_latent_candidate_fast(hyp, nodes, transitions, labels, initial_obs, env_id,
                                         precomputed_lat=precomputed_lat)
    if len(initial_obs) + len(hyp.var_names) > 6:
        from phase23.fast_fit2 import fit_latent_candidate_fast2
        return fit_latent_candidate_fast2(hyp, nodes, transitions, labels, initial_obs, env_id,
                                          precomputed_lat=precomputed_lat)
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
    actions = {}; statuses = {}; reasons = {}; unresolved = []
    for label in labels:
        recs = [t for t in transitions if t.action == label]
        if not recs:
            upd = hyp.updates.get(label, tuple(E.Var(n) for n in hyp.var_names))
            effects = {n: upd[i] for i, n in enumerate(hyp.var_names)
                       if E.render(upd[i]) != E.render(E.Var(n))}
            actions[label] = ActionRule(label=label, precondition=E.const(True),
                                        effects=effects, status="UNKNOWN")
            statuses[label] = "INSUFFICIENT"; reasons[label] = "no_observations_for_action"
            continue
        pre_ex = []; pre_seen = set(); accepted = []; acc_seen = set()
        for t in recs:
            bfull = tuple(t.before_obs) + tuple(lat[t.node_id])
            key = (bfull, bool(t.accepted))
            if key not in pre_seen:
                pre_seen.add(key); pre_ex.append((_env(all_names, bfull), bool(t.accepted)))
            if t.accepted:
                akey = bfull + (t.after_obs,)
                if akey not in acc_seen:
                    acc_seen.add(akey); accepted.append((t, bfull))
        pre_expr = _fast_bool_expr(all_names, all_types, pre_ex)
        if pre_expr is None:
            # generalized condition synthesis fallback (bounded; skipped for wide feature sets)
            if len(all_names) <= 7 and len(pre_ex) <= 72:
                try:
                    fit = synthesize_expression(all_names, all_types, pre_ex, "bool",
                                                max_depth=2, max_candidates=1)
                    pre_expr = fit.expr if fit.fitted else None
                except Exception:
                    pre_expr = None
        if pre_expr is None:
            return None, f"precondition_fit_failed:{label}:outside_supported_boolean_class"
        effects = {}
        upd = hyp.updates.get(label, tuple(E.Var(n) for n in hyp.var_names))
        for i, hn in enumerate(hyp.var_names):
            if E.render(upd[i]) != E.render(E.Var(hn)):
                effects[hn] = upd[i]
        for i, name in enumerate(obs_names):
            if not any(t.after_obs[i] != t.before_obs[i] for t, _ in accepted):
                continue
            ex = []; ex_seen = set()
            for t, bfull in accepted:
                key = (bfull, t.after_obs[i])
                if key in ex_seen: continue
                ex_seen.add(key); ex.append((_env(all_names, bfull), t.after_obs[i]))
            fit = _fit_effect24(all_names, all_types, ex, obs_types[name], max_depth=2)
            if fit is None:
                return None, f"effect_fit_failed:{label}:{name}:outside_phase24_expression_class"
            effects[name] = fit.expr
        actions[label] = ActionRule(
            label=label, precondition=pre_expr, effects=effects,
            status="SUPPORTED_WITHIN_SCOPE",
            applicability={"observed_states": len({t.before_obs for t in recs})},
            validation_scope={"evidence_records": len(recs), "accepted": len(accepted)})
        statuses[label] = "SURVIVED"; reasons[label] = "consistent_with_observed_evidence"
    model = _assemble_model(env_id, all_names, all_types, initial_full, actions,
                            status="SUPPORTED_WITHIN_SCOPE" if all(s == "SURVIVED" for s in statuses.values()) else "UNKNOWN",
                            unresolved=unresolved,
                            metadata={"latent_vars": list(hyp.var_names), "hypothesis": hyp.name,
                                      "hypothesis_params": hyp.params, "synthesis": "phase24_conditional_affine_plus_primitives"})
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
