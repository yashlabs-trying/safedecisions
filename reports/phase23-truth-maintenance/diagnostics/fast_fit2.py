"""Phase23 bounded conditional-affine effect synthesis (no frozen edits)."""
from __future__ import annotations
import itertools
from typing import Any, Dict, List, Tuple
from phase17 import expr as E
from phase17.learner import FitResult, synthesize_expression
from phase21.engine import (_types_for, _hypothesis_consistent, _fast_bool_expr,
                            _assemble_model, _outcome_same, _env)
from phase17.model import ActionRule


def _dedup_examples(var_names, examples):
    seen = {}; out = []
    for env, y in examples:
        key = tuple(env.get(v) for v in var_names)
        if key in seen:
            if seen[key] != y:
                return None
            continue
        seen[key] = y
        out.append((env, y))
    return out


def _fit_numeric_cond(var_names, var_types, examples, target_type, max_depth=2, max_calls=2600):
    examples = _dedup_examples(var_names, examples)
    if not examples:
        return None
    if len(examples) > 84:
        # deterministic subsample retaining boundary examples
        step = max(1, len(examples) // 84)
        sampled = examples[::step][:84]
        for e in examples[-8:]:
            if e not in sampled and len(sampled) < 92:
                sampled.append(e)
        examples = sampled
    n = len(examples)
    envs = [e for e, _ in examples]
    ys = [y for _, y in examples]
    full = (1 << n) - 1

    # constants
    vals = set()
    for env, y in examples:
        if isinstance(y, (int, float)) and not isinstance(y, bool): vals.add(y)
        for v in var_names:
            if var_types.get(v) in ("int", "real"):
                x = env.get(v)
                if isinstance(x, (int, float)) and not isinstance(x, bool): vals.add(x)
    vals.update({0, 1, -1, 2, 3, 4, 5})
    vals = sorted([v for v in vals if isinstance(v, (int, float)) and abs(v) <= 100000],
                  key=lambda x: (abs(x), x))[:20]
    numeric_vars = [v for v in var_names if var_types.get(v) in ("int", "real")]
    bool_vars = [v for v in var_names if var_types.get(v) == "bool"]

    terms = []
    def add(e):
        terms.append(e)
    for c in vals:
        add(E.const(c))
    for v in numeric_vars:
        add(E.Var(v))
        for c in vals:
            if c in (0, 1, 2, 3, 4, 5, -1):
                add(E.Op("add", E.Var(v), E.const(c)))
                add(E.Op("sub", E.Var(v), E.const(c)))
            if isinstance(c, int) and 0 < c <= 4:
                add(E.Op("mul", E.Var(v), E.const(c)))
    for b in bool_vars:
        add(E.If(E.Var(b), E.const(1), E.const(0)))
        add(E.If(E.Op("not", E.Var(b)), E.const(1), E.const(0)))
    for a, b in itertools.combinations(numeric_vars, 2):
        add(E.Op("add", E.Var(a), E.Var(b)))
        add(E.Op("sub", E.Var(a), E.Var(b)))
        add(E.Op("sub", E.Var(b), E.Var(a)))
        add(E.Op("mul", E.Var(a), E.Var(b)))

    # dedup terms by render
    uniq = []; seen_t = set()
    for t in terms:
        r = E.render(t)
        if r not in seen_t:
            seen_t.add(r); uniq.append(t)
    terms = uniq
    term_masks = []
    for t in terms:
        fn = E.compile_py(t); mask = 0; ok = True
        try:
            for i, env in enumerate(envs):
                if fn(env) == ys[i]:
                    mask |= 1 << i
        except Exception:
            ok = False
        term_masks.append(mask if ok else 0)

    memo = {}
    calls = [0]
    def base_expr(subset):
        for expr, m in zip(terms, term_masks):
            if (m & subset) == subset:
                return expr
        return None

    def find(subset, depth):
        if subset == 0:
            return None
        key = (subset, depth)
        if key in memo:
            return memo[key]
        calls[0] += 1
        if calls[0] > max_calls:
            memo[key] = None; return None
        b = base_expr(subset)
        if b is not None:
            memo[key] = b; return b
        if depth <= 0:
            memo[key] = None; return None
        # predicates: literal comparisons over vars
        preds = []
        seen_m = set()
        def add_pred(expr):
            try:
                fn = E.compile_py(expr); mask = 0
                for i, env in enumerate(envs):
                    if bool(fn(env)): mask |= 1 << i
            except Exception:
                return
            s1 = subset & mask; s0 = subset & ~mask
            if s1 == 0 or s0 == 0 or mask in seen_m: return
            seen_m.add(mask)
            # score target mean/variance separation and balance
            n1 = bin(s1).count("1"); n0 = bin(s0).count("1")
            y1 = [ys[i] for i in range(n) if s1 & (1 << i)]
            y0 = [ys[i] for i in range(n) if s0 & (1 << i)]
            if numeric_target:
                m1 = sum(y1)/max(1,len(y1)); m0 = sum(y0)/max(1,len(y0))
                score = abs(m1-m0) - 0.001*abs(n1-n0)
            else:
                score = len(set(y1) ^ set(y0))
            preds.append((score, expr, s1, s0))
        numeric_target = target_type in ("int", "real")
        for b in bool_vars:
            add_pred(E.Var(b)); add_pred(E.Op("not", E.Var(b)))
        for v in numeric_vars:
            uniqv = sorted({env.get(v) for env in envs if isinstance(env.get(v), (int,float)) and not isinstance(env.get(v), bool)})
            if len(uniqv) > 10: uniqv = uniqv[:10]
            for c in uniqv:
                for op in ("eq","ne","le","lt","ge","gt"):
                    add_pred(E.Op(op, E.Var(v), E.const(c)))
        preds.sort(key=lambda z: (-z[0], -min(bin(z[2]).count("1"), bin(z[3]).count("1"))))
        for _, pred, s1, s0 in preds[:32]:
            le = find(s1, depth-1)
            if le is None: continue
            re = find(s0, depth-1)
            if re is None: continue
            if le == re:
                res = le
            else:
                res = E.If(pred, le, re)
            memo[key] = res
            return res
        memo[key] = None
        return None

    expr = find(full, max_depth)
    if expr is None:
        return None
    return FitResult(expr, [], True)


def _fit_effect(var_names, var_types, examples, target_type):
    if target_type == "bool":
        # fast boolean first then shallow conditional fallback via Phase17 depth 1
        ex_d = _dedup_examples(var_names, examples)
        if not ex_d: return None
        # try simple literal via phase21 fast bool (needs all examples bool)
        try:
            e = _fast_bool_expr(var_names, var_types, examples)
            if e is not None: return FitResult(e, [], True)
        except Exception:
            pass
        ef = synthesize_expression(var_names, var_types, examples, "bool", max_depth=1, max_candidates=1)
        return ef if ef.fitted else None
    return _fit_numeric_cond(var_names, var_types, examples, target_type, max_depth=2)


def fit_latent_candidate_fast2(hyp, nodes, transitions, labels, initial_obs, env_id,
                               max_depth: int = 4, precomputed_lat=None):
    n_obs = len(initial_obs)
    obs_names = [f"v{i}" for i in range(n_obs)]
    obs_types = _types_for(initial_obs, transitions, n_obs)
    if obs_types is None: return None, "unsupported_observation_type"
    lat = precomputed_lat
    if lat is None:
        lat, reason = _hypothesis_consistent(hyp, nodes, transitions, obs_names)
        if lat is None: return None, reason
    all_names = obs_names + list(hyp.var_names)
    all_types = dict(obs_types); all_types.update(hyp.var_types)
    initial_full = tuple(initial_obs) + tuple(hyp.initial)
    actions = {}; statuses = {}; reasons = {}; unresolved = []
    for label in labels:
        recs = [t for t in transitions if t.action == label]
        if not recs:
            upd = hyp.updates.get(label, tuple(E.Var(n) for n in hyp.var_names))
            effects = {n: upd[i] for i, n in enumerate(hyp.var_names) if E.render(upd[i]) != E.render(E.Var(n))}
            actions[label] = ActionRule(label=label, precondition=E.const(True), effects=effects, status="UNKNOWN")
            statuses[label] = "INSUFFICIENT"; reasons[label] = "no_observations_for_action"; continue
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
            return None, f"precondition_fit_failed:{label}:outside_simple_boolean_class"
        effects = {}
        upd = hyp.updates.get(label, tuple(E.Var(n) for n in hyp.var_names))
        for i, hn in enumerate(hyp.var_names):
            if E.render(upd[i]) != E.render(E.Var(hn)):
                effects[hn] = upd[i]
        for i, name in enumerate(obs_names):
            if not any(t.after_obs[i] != t.before_obs[i] for t, _ in accepted): continue
            ex = []; ex_seen = set()
            for t, bfull in accepted:
                key = (bfull, t.after_obs[i])
                if key in ex_seen: continue
                ex_seen.add(key); ex.append((_env(all_names, bfull), t.after_obs[i]))
            fit = _fit_effect(all_names, all_types, ex, obs_types[name])
            if fit is None:
                return None, f"effect_fit_failed:{label}:{name}:outside_conditional_affine_class"
            effects[name] = fit.expr
        actions[label] = ActionRule(label=label, precondition=pre_expr, effects=effects,
                                     status="SUPPORTED_WITHIN_SCOPE",
                                     applicability={"observed_states": len({t.before_obs for t in recs})},
                                     validation_scope={"evidence_records": len(recs), "accepted": len(accepted)})
        statuses[label] = "SURVIVED"; reasons[label] = "consistent_with_observed_evidence"
    model = _assemble_model(env_id, all_names, all_types, initial_full, actions,
                            status="SUPPORTED_WITHIN_SCOPE" if all(s == "SURVIVED" for s in statuses.values()) else "UNKNOWN",
                            unresolved=unresolved,
                            metadata={"latent_vars": list(hyp.var_names), "hypothesis": hyp.name,
                                      "hypothesis_params": hyp.params})
    for t in transitions:
        bfull = tuple(t.before_obs) + tuple(lat[t.node_id])
        afull = tuple(t.after_obs) + tuple(lat[t.child_id])
        try: out = model.step(bfull, t.action)
        except Exception as exc: return None, f"model_step_exception:{type(exc).__name__}:{exc}"
        if not _outcome_same(out, t.accepted, afull, t.reward, t.terminated, t.invariants):
            return None, "model_does_not_fit_augmented_evidence"
    return (model, statuses, reasons, lat), None
