"""Generic compact latent-state hypothesis library for Phase 21.

Each hypothesis specifies:
- latent variable names/types and initial value(s);
- deterministic update expressions per action (applied when the action is accepted);
- no benchmark-specific action names, ids or constants.

Observed transition rules are synthesized separately over visible + latent variables.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from phase17 import expr as E


def _not(x): return E.Op("not", x)
def _and(a, b): return E.Op("and", a, b)
def _add(a, b): return E.Op("add", a, b)
def _sub(a, b): return E.Op("sub", a, b)
def _eq(a, b): return E.Op("eq", a, b)
def _ge(a, b): return E.Op("ge", a, b)
def _gt(a, b): return E.Op("gt", a, b)
def _le(a, b): return E.Op("le", a, b)
def _const(v): return E.const(v)
def _var(n): return E.Var(n)


@dataclass
class LatentHypothesis:
    family: str
    var_names: Tuple[str, ...]
    var_types: Dict[str, str]
    initial: Tuple[Any, ...]
    updates: Dict[str, Tuple[E.Expr, ...]]
    complexity: int
    params: Dict[str, Any] = field(default_factory=dict)
    description: str = ""

    @property
    def name(self) -> str:
        p = ",".join(f"{k}={v}" for k, v in sorted(self.params.items()))
        return f"{self.family}[{p};init={list(self.initial)}]"

    def _cov(self, label: str) -> Tuple[E.Expr, ...]:
        if label in self.updates:
            return self.updates[label]
        return tuple(_var(n) for n in self.var_names)

    def update_fns(self):
        fns = {}
        for label, exprs in self.updates.items():
            fns[label] = [E.compile_py(x) for x in exprs]
        return fns

    def apply(self, latent: Tuple[Any, ...], label: str, obs: Tuple[Any, ...],
              obs_names: List[str], fns=None) -> Tuple[Any, ...]:
        exprs = self._cov(label)
        env = {obs_names[i]: obs[i] for i in range(len(obs_names))}
        for i, n in enumerate(self.var_names):
            env[n] = latent[i]
        if fns is not None and label in fns:
            use = fns[label]
            vals = []
            for i, fn in enumerate(use):
                try:
                    vals.append(fn(env))
                except Exception:
                    vals.append(latent[i])
            return tuple(vals)
        vals = []
        for i, ex in enumerate(exprs):
            try:
                vals.append(E.evaluate(ex, env))
            except Exception:
                vals.append(latent[i])
        return tuple(vals)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "family": self.family,
            "params": self.params,
            "initial": list(self.initial),
            "var_names": list(self.var_names),
            "var_types": dict(self.var_types),
            "complexity": self.complexity,
            "name": self.name,
        }


def generate_hypotheses(labels: List[str]) -> List[LatentHypothesis]:
    """Generate compact competing latent explanations in increasing complexity order."""
    labels = list(labels)
    n = len(labels)
    hs: List[LatentHypothesis] = []

    # 1. Boolean toggle (no reset).
    for T in labels:
        for init in (False, True):
            upd = {T: (_not(_var("h0")),)}
            hs.append(LatentHypothesis(
                "bool_toggle", ("h0",), {"h0": "bool"}, (init,), upd, 1,
                {"toggle": T}, "hidden boolean toggled by one action"))
    # 2. Previous-action flag: true iff the previous accepted action was T.
    for T in labels:
        for init in (False, True):
            upd = {a: ((_const(True) if a == T else _const(False)),) for a in labels}
            hs.append(LatentHypothesis(
                "prev_action_flag", ("h0",), {"h0": "bool"}, (init,), upd, 1,
                {"trigger": T}, "hidden boolean = last action was trigger"))
    # 3. Boolean set/reset and toggle/reset.
    for A in labels:
        for B in labels:
            if A == B:
                continue
            for init in (False, True):
                upd = {A: (_const(True),), B: (_const(False),)}
                hs.append(LatentHypothesis(
                    "bool_set_reset", ("h0",), {"h0": "bool"}, (init,), upd, 2,
                    {"set_true": A, "set_false": B}, "hidden boolean set/reset by two actions"))
            for init in (False, True):
                upd = {A: (_not(_var("h0")),), B: (_const(False),)}
                hs.append(LatentHypothesis(
                    "bool_toggle_reset", ("h0",), {"h0": "bool"}, (init,), upd, 2,
                    {"toggle": A, "reset": B}, "hidden boolean toggled/reset"))
    # 4. Increment/reset counter (unbounded observed range).
    for I in labels:
        for R in labels:
            if I == R:
                continue
            for init in (0, 1, 2):
                upd = {I: (_add(_var("h0"), _const(1)),), R: (_const(0),)}
                hs.append(LatentHypothesis(
                    "counter_inc_reset", ("h0",), {"h0": "int"}, (init,), upd, 2,
                    {"inc": I, "reset": R}, "hidden unbounded counter"))
    # 5. Capped increment/reset counter.
    for cap in (2, 3, 4):
        for I in labels:
            for R in labels:
                if I == R:
                    continue
                inc_expr = E.If(_ge(_var("h0"), _const(cap)), _const(cap),
                                _add(_var("h0"), _const(1)))
                for init in range(0, cap + 1):
                    upd = {I: (inc_expr,), R: (_const(0),)}
                    hs.append(LatentHypothesis(
                        "counter_inc_cap_reset", ("h0",), {"h0": "int"}, (init,), upd, 3,
                        {"inc": I, "reset": R, "cap": cap}, "hidden capped counter"))
    # 6. Up/down capped counter.
    for cap in (2, 3, 4):
        for U in labels:
            for D in labels:
                if U == D:
                    continue
                up = E.If(_ge(_var("h0"), _const(cap)), _const(cap),
                          _add(_var("h0"), _const(1)))
                down = E.If(_le(_var("h0"), _const(0)), _const(0),
                            _sub(_var("h0"), _const(1)))
                for init in range(0, cap + 1):
                    upd = {U: (up,), D: (down,)}
                    hs.append(LatentHypothesis(
                        "counter_up_down_cap", ("h0",), {"h0": "int"}, (init,), upd, 3,
                        {"up": U, "down": D, "cap": cap}, "hidden capped balance counter"))
    # 7. Finite mode/modular cycle with optional reset.
    for K in (2, 3, 4, 5):
        for A in labels:
            inc_mod = E.Op("mod", _add(_var("h0"), _const(1)), _const(K))
            resets: List[Optional[str]] = [None] + [b for b in labels if b != A]
            for R in resets:
                for init in range(0, K):
                    upd = {A: (inc_mod,)}
                    if R is not None:
                        upd[R] = (_const(0),)
                    hs.append(LatentHypothesis(
                        "mode_cycle", ("h0",), {"h0": "int"}, (init,), upd, 3,
                        {"cycle": A, "mod": K, "reset": R}, "hidden finite mode / modular counter"))
    # 8. Delayed timer: pending flag + countdown timer.
    for S in labels:
        for T in labels:
            if S == T:
                continue
            reset_opts: List[Optional[str]] = [None] + [c for c in labels if c not in (S, T)]
            for C in reset_opts:
                for D in (1, 2, 3):
                    upd = {
                        S: (_const(True), _const(D)),
                        T: (E.If(_eq(_var("h1"), _const(1)), _const(False), _var("h0")),
                            E.If(_gt(_var("h1"), _const(0)),
                                 _sub(_var("h1"), _const(1)), _const(0))),
                    }
                    if C is not None:
                        upd[C] = (_const(False), _const(0))
                    hs.append(LatentHypothesis(
                        "delay_timer", ("h0", "h1"), {"h0": "bool", "h1": "int"},
                        (False, 0), upd, 4,
                        {"start": S, "tick": T, "clear": C, "delay": D},
                        "hidden pending flag + countdown timer"))
    # 9. Two interacting boolean flags.
    for T0 in labels:
        for T1 in labels:
            if T0 == T1:
                continue
            for init in ((False, False), (False, True), (True, False), (True, True)):
                upd = {
                    T0: (_not(_var("h0")), _var("h1")),
                    T1: (_var("h0"), _not(_var("h1"))),
                }
                hs.append(LatentHypothesis(
                    "two_flags", ("h0", "h1"), {"h0": "bool", "h1": "bool"}, init,
                    upd, 4, {"toggle0": T0, "toggle1": T1},
                    "two interacting hidden booleans"))
    # 10. Hidden boolean flag + hidden counter.
    for T in labels:
        for I in labels:
            for R in labels:
                if len({T, I, R}) != 3:
                    continue
                for init_f in (False, True):
                    for init_c in (0, 1):
                        upd = {
                            T: (_not(_var("h0")), _var("h1")),
                            I: (_var("h0"), _add(_var("h1"), _const(1))),
                            R: (_var("h0"), _const(0)),
                        }
                        hs.append(LatentHypothesis(
                            "flag_counter", ("h0", "h1"), {"h0": "bool", "h1": "int"},
                            (init_f, init_c), upd, 5,
                            {"toggle": T, "inc": I, "reset_counter": R},
                            "interacting hidden boolean flag and counter"))
    return hs


def family_counts(hs: List[LatentHypothesis]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for h in hs:
        out[h.family] = out.get(h.family, 0) + 1
    return out
