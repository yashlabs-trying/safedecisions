"""Generic latent-state hypothesis library, predictive-state features, mutation
and composition. No benchmark ids/constants; all parameters are labels or
small mathematical bounds."""
from __future__ import annotations
import copy
from dataclasses import replace
from typing import Any, Dict, List, Optional, Sequence, Tuple
from phase17 import expr as E
from phase21.hypotheses import LatentHypothesis, generate_hypotheses as base_generate
from phase21.hypotheses import _not, _add, _sub, _eq, _ge, _gt, _le, _const, _var


def _rename_expr(e: Any, mapping: Dict[str, str]) -> Any:
    if isinstance(e, tuple):
        if len(e) == 2 and e[0] == "var":
            return E.Var(mapping.get(e[1], e[1]))
        return tuple(_rename_expr(x, mapping) if isinstance(x, tuple) else x for x in e)
    return e


def _prefix_hyp(h: LatentHypothesis, prefix: str, new_names: Sequence[str] | None = None):
    names = list(new_names or [prefix + n for n in h.var_names])
    mapping = {old: new for old, new in zip(h.var_names, names)}
    types = {mapping[k]: v for k, v in h.var_types.items()}
    updates = {}
    for lab, exprs in h.updates.items():
        updates[lab] = tuple(_rename_expr(x, mapping) for x in exprs)
    return LatentHypothesis(h.family, tuple(names), types, tuple(h.initial), updates, h.complexity, dict(h.params), h.description), mapping


def _identity_exprs(h: LatentHypothesis):
    return tuple(E.Var(n) for n in h.var_names)


def compose_hypotheses(h1: LatentHypothesis, h2: LatentHypothesis, labels: Sequence[str],
                       prefix1: str = "a_", prefix2: str = "b_") -> LatentHypothesis:
    a, m1 = _prefix_hyp(h1, prefix1)
    b, m2 = _prefix_hyp(h2, prefix2)
    names = tuple(a.var_names) + tuple(b.var_names)
    types = dict(a.var_types); types.update(b.var_types)
    init = tuple(a.initial) + tuple(b.initial)
    upd = {}
    for lab in labels:
        ea = a.updates.get(lab)
        eb = b.updates.get(lab)
        if ea is None and eb is None:
            continue
        upd[lab] = (tuple(ea) if ea is not None else tuple(E.Var(n) for n in a.var_names)) + \
                   (tuple(eb) if eb is not None else tuple(E.Var(n) for n in b.var_names))
    params = {"component1": h1.name, "component2": h2.name}
    return LatentHypothesis("composed", names, types, init, upd,
                            min(12, h1.complexity + h2.complexity + 1), params,
                            f"composition of {h1.family} and {h2.family}")


def predictive_state_hypotheses(labels: Sequence[str]) -> List[LatentHypothesis]:
    """Generic history-abstraction families: accepted-action feature counts, ages,
    and last-action indicators. These are predictive-state representations built
    from raw action history, not benchmark-specific rules."""
    labels = list(labels); hs: List[LatentHypothesis] = []
    if len(labels) <= 4:
        for cap in (2, 3, 4):
            names = tuple(f"cnt_{i}" for i in range(len(labels)))
            types = {n: "int" for n in names}
            upd = {}
            for i, lab in enumerate(labels):
                exprs = []
                for j in range(len(labels)):
                    if i == j:
                        exprs.append(E.If(_ge(_var(names[j]), _const(cap)), _const(cap),
                                          _add(_var(names[j]), _const(1))))
                    else:
                        exprs.append(_var(names[j]))
                upd[lab] = tuple(exprs)
            hs.append(LatentHypothesis("psr_action_counts", names, types,
                                       tuple(0 for _ in labels), upd, 3 + len(labels),
                                       {"cap": cap}, "predictive action-count state features"))
        # age since each action, saturated
        for cap in (3, 5):
            names = tuple(f"age_{i}" for i in range(len(labels)))
            types = {n: "int" for n in names}
            upd = {}
            for i, lab in enumerate(labels):
                exprs = []
                for j in range(len(labels)):
                    if i == j:
                        exprs.append(_const(0))
                    else:
                        exprs.append(E.If(_ge(_var(names[j]), _const(cap)), _const(cap),
                                          _add(_var(names[j]), _const(1))))
                upd[lab] = tuple(exprs)
            hs.append(LatentHypothesis("psr_action_ages", names, types,
                                       tuple(cap for _ in labels), upd, 4 + len(labels),
                                       {"cap": cap}, "predictive time-since-action features"))
        if len(labels) <= 3:
            names = tuple(f"last_{i}" for i in range(len(labels)))
            types = {n: "bool" for n in names}
            upd = {}
            for i, lab in enumerate(labels):
                upd[lab] = tuple(_const(True) if j == i else _const(False) for j in range(len(labels)))
            for init_code in range(min(3, 1 << len(labels))):
                init = tuple(bool((init_code >> j) & 1) for j in range(len(labels)))
                hs.append(LatentHypothesis("psr_last_action", names, types, init, upd,
                                           4 + len(labels), {"onehot": True},
                                           "predictive last-action one-hot state"))
    hs.append(LatentHypothesis("psr_last_action_single", ("last",), {"last": "int"}, (0,),
                               {lab: (_const(i + 1),) for i, lab in enumerate(labels)},
                               2 + len(labels), {}, "predictive last-action code"))
    return hs


def additional_counter_hypotheses(labels: Sequence[str]) -> List[LatentHypothesis]:
    labels = list(labels); hs: List[LatentHypothesis] = []
    # monotone counter without reset
    for I in labels:
        for init in (0, 1):
            upd = {I: (_add(_var("h0"), _const(1)),)}
            hs.append(LatentHypothesis("counter_inc_only", ("h0",), {"h0": "int"},
                                       (init,), upd, 2, {"inc": I}, "monotone hidden counter"))
    # capped counter without reset
    for cap in (2, 3, 4):
        for I in labels:
            for init in (0, 1, 2):
                inc = E.If(_ge(_var("h0"), _const(cap)), _const(cap), _add(_var("h0"), _const(1)))
                hs.append(LatentHypothesis("counter_cap_only", ("h0",), {"h0": "int"},
                                           (init,), {I: (inc,)}, 3, {"inc": I, "cap": cap},
                                           "capped monotone hidden counter"))
    # counter with increment and two distinct reset-like actions (trigger+clear)
    for I in labels:
        others = [x for x in labels if x != I]
        for ri in range(len(others)):
            for rj in range(ri + 1, len(others)):
                R1, R2 = others[ri], others[rj]
                for init in (0, 1):
                    upd = {I: (_add(_var("h0"), _const(1)),), R1: (_const(0),), R2: (_const(0),)}
                    hs.append(LatentHypothesis("counter_inc_two_resets", ("h0",), {"h0": "int"},
                                               (init,), upd, 3, {"inc": I, "reset1": R1, "reset2": R2},
                                               "hidden counter with two reset conditions"))
    # hidden bounded clock/timer with separate advance/reset and no pending bit
    for cap in (2, 3, 4, 5):
        for A in labels:
            for R in labels:
                if A == R: continue
                adv = E.Op("mod", _add(_var("h0"), _const(1)), _const(cap))
                for init in range(cap):
                    hs.append(LatentHypothesis("timer_cycle", ("h0",), {"h0": "int"},
                                               (init,), {A: (adv,), R: (_const(0),)}, 3,
                                               {"advance": A, "reset": R, "mod": cap},
                                               "hidden cyclic timer"))
    return hs


def generate_hypotheses24(labels: Sequence[str], include_psr: bool = True,
                          include_extra: bool = True) -> List[LatentHypothesis]:
    hs = list(base_generate(list(labels)))
    if include_extra:
        hs.extend(additional_counter_hypotheses(labels))
    if include_psr:
        hs.extend(predictive_state_hypotheses(labels))
    return hs


def simple_components(labels: Sequence[str], limit: int = 28) -> List[LatentHypothesis]:
    """Small generic component pool for explicit compositional search."""
    labels = list(labels); out: List[LatentHypothesis] = []
    for T in labels:
        for init in (False, True):
            out.append(LatentHypothesis("bool_toggle", ("h0",), {"h0": "bool"}, (init,),
                                        {T: (_not(_var("h0")),)}, 1, {"toggle": T}))
    for I in labels:
        for R in labels:
            if I == R: continue
            for init in (0, 1):
                out.append(LatentHypothesis("counter_inc_reset", ("h0",), {"h0": "int"}, (init,),
                                            {I: (_add(_var("h0"), _const(1)),), R: (_const(0),)}, 2,
                                            {"inc": I, "reset": R}))
    for S in labels:
        for T in labels:
            if S == T: continue
            for d in (1, 2):
                out.append(LatentHypothesis("delay_timer", ("h0", "h1"), {"h0": "bool", "h1": "int"},
                                            (False, 0),
                                            {S: (_const(True), _const(d)),
                                             T: (E.If(_eq(_var("h1"), _const(1)), _const(False), _var("h0")),
                                                 E.If(_gt(_var("h1"), _const(0)), _sub(_var("h1"), _const(1)), _const(0)))},
                                            4, {"start": S, "tick": T, "delay": d}))
    for A in labels:
        for K in (2, 3):
            for init in (0, 1):
                out.append(LatentHypothesis("mode_cycle", ("h0",), {"h0": "int"}, (init,),
                                            {A: (E.Op("mod", _add(_var("h0"), _const(1)), _const(K)),)},
                                            2, {"cycle": A, "mod": K, "reset": None}))
    return out[:limit]


def composed_hypotheses(labels: Sequence[str], limit: int = 96) -> List[LatentHypothesis]:
    comps = simple_components(labels)
    out: List[LatentHypothesis] = []
    seen = set()
    # prioritize combinations of distinct mechanism classes and single-var components
    for i in range(len(comps)):
        for j in range(i + 1, len(comps)):
            h1, h2 = comps[i], comps[j]
            if h1.family == h2.family and h1.var_names == h2.var_names and h1.params == h2.params:
                continue
            if len(h1.var_names) + len(h2.var_names) > 4:
                continue
            h = compose_hypotheses(h1, h2, labels)
            if h.name in seen: continue
            seen.add(h.name); out.append(h)
            if len(out) >= limit:
                return out
    return out


def mutate_hypothesis(hyp: LatentHypothesis, labels: Sequence[str],
                      max_variants: int = 8) -> List[LatentHypothesis]:
    """Structured mathematical hypothesis evolution operators."""
    labels = list(labels); out: List[LatentHypothesis] = []
    seen = {hyp.name}
    def add(h):
        if h.name not in seen and len(out) < max_variants:
            seen.add(h.name); out.append(h)
    # parameter mutations
    for key, val in list(hyp.params.items()):
        if isinstance(val, bool):
            opts = [not val]
        elif isinstance(val, int):
            opts = [val + 1, max(0, val - 1)]
            if key == "delay": opts = [val + 1, val - 1] if val > 1 else [val + 1]
            if key in ("cap", "mod"): opts = [val + 1, val - 1] if val > 1 else [val + 1]
        else:
            continue
        for nv in opts:
            if key in ("cap", "mod") and nv > 6: continue
            if key == "delay" and nv > 6: continue
            if nv == val: continue
            p = dict(hyp.params); p[key] = nv
            # update canonical formula for known parametric families
            upd = copy.deepcopy(hyp.updates); init = hyp.initial
            try:
                if hyp.family == "counter_inc_cap_reset" and key == "cap":
                    I, R = p["inc"], p["reset"]
                    inc = E.If(_ge(_var("h0"), _const(nv)), _const(nv), _add(_var("h0"), _const(1)))
                    upd = {I: (inc,), R: (_const(0),)}
                    init = tuple(min(v, nv) for v in init)
                elif hyp.family == "counter_cap_only" and key == "cap":
                    I = p["inc"]
                    inc = E.If(_ge(_var("h0"), _const(nv)), _const(nv), _add(_var("h0"), _const(1)))
                    upd = {I: (inc,)}; init = tuple(min(v, nv) for v in init)
                elif hyp.family == "mode_cycle" and key == "mod":
                    A = p["cycle"]; R = p.get("reset")
                    upd = {A: (E.Op("mod", _add(_var("h0"), _const(1)), _const(nv)),)}
                    if R is not None: upd[R] = (_const(0),)
                    init = tuple(v % nv for v in init)
                elif hyp.family == "timer_cycle" and key == "mod":
                    A = p["advance"]; R = p["reset"]
                    upd = {A: (E.Op("mod", _add(_var("h0"), _const(1)), _const(nv)),), R: (_const(0),)}
                elif hyp.family == "delay_timer" and key == "delay":
                    S = p["start"]; T = p["tick"]; C = p.get("clear")
                    upd = {S: (_const(True), _const(nv)),
                           T: (E.If(_eq(_var("h1"), _const(1)), _const(False), _var("h0")),
                               E.If(_gt(_var("h1"), _const(0)), _sub(_var("h1"), _const(1)), _const(0)))}
                    if C is not None: upd[C] = (_const(False), _const(0))
                add(LatentHypothesis(hyp.family, hyp.var_names, hyp.var_types, init, upd,
                                     hyp.complexity, p, f"mutated({hyp.family}:{key}={nv})"))
            except Exception:
                pass
    # initial value mutations
    for i, old in enumerate(hyp.initial):
        opts = []
        if isinstance(old, bool): opts = [not old]
        elif isinstance(old, int): opts = [x for x in (0, 1, old + 1, old - 1) if x >= 0 and x != old]
        for nv in opts[:2]:
            init = list(hyp.initial); init[i] = nv
            h = copy.copy(hyp); h.initial = tuple(init); h.params = dict(hyp.params)
            h.params["initial_override"] = list(init)
            h.description = f"mutated(initial:{old}->{nv})"
            h.family = hyp.family
            # ensure unique name includes initial
            add(LatentHypothesis(hyp.family, hyp.var_names, dict(hyp.var_types), tuple(init),
                                 copy.deepcopy(hyp.updates), hyp.complexity, h.params, h.description))
    # add a conditional guard / combined mechanism by composition with simple timer/flag
    try:
        extra = simple_components(labels, limit=10)
        for e in extra[:3]:
            add(compose_hypotheses(hyp, e, labels, prefix1="m_", prefix2="x_"))
    except Exception:
        pass
    return out
