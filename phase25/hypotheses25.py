"""Generic Phase25 hybrid symbolic/mathematical latent families.

Adds guarded/coupled/multi-scalar mechanism representations without benchmark ids.
All updates are generic expressions built from the observed action labels and
small mathematical parameter bounds.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Sequence, Tuple
from phase17 import expr as E
from phase21.hypotheses import LatentHypothesis, generate_hypotheses as base_generate
from phase24.hypotheses24 import generate_hypotheses24


def _var(n): return E.Var(n)
def _const(v): return E.const(v)
def _not(x): return E.Op("not", x)
def _add(a, b): return E.Op("add", a, b)
def _sub(a, b): return E.Op("sub", a, b)
def _ge(a, b): return E.Op("ge", a, b)


def hybrid_hypotheses(labels: Sequence[str]) -> List[LatentHypothesis]:
    labels = list(labels); hs: List[LatentHypothesis] = []
    n = len(labels)
    # guarded flag-counter: toggle flag; increment counter only when flag true; claim resets counter
    if n >= 3:
        for T in labels:
            for I in labels:
                if I == T: continue
                for R in labels:
                    if R in (T, I): continue
                    for cap in (2, 3, 4):
                        for init_f in (False, True):
                            for init_c in (0, 1, 2):
                                inc = E.If(_var("h0"), E.If(_ge(_var("h1"), _const(cap)), _const(cap), _add(_var("h1"), _const(1))), _var("h1"))
                                upd = {T: (_not(_var("h0")), _var("h1")),
                                       I: (_var("h0"), inc),
                                       R: (_var("h0"), _const(0))}
                                hs.append(LatentHypothesis("guarded_flag_counter", ("h0", "h1"),
                                                           {"h0": "bool", "h1": "int"}, (init_f, init_c), upd, 5,
                                                           {"toggle": T, "inc": I, "claim": R, "cap": cap},
                                                           "guarded flag-conditioned counter"))
    # guarded two-flag permission/state mechanism
    if n >= 3:
        for T in labels:
            for P in labels:
                if P == T: continue
                for W in labels:
                    if W in (T, P): continue
                    for init in ((False, False), (False, True), (True, False), (True, True)):
                        upd = {T: (_not(_var("h0")), _var("h1")),
                               P: (_var("h0"), E.If(_var("h0"), _const(True), _var("h1"))),
                               W: (_var("h0"), _var("h1"))}
                        hs.append(LatentHypothesis("guarded_two_flags", ("h0", "h1"),
                                                   {"h0": "bool", "h1": "bool"}, init, upd, 5,
                                                   {"toggle": T, "promote": P, "write": W},
                                                   "guarded permission/inheritance flags"))
    # independent counter pair with shared claim/reset
    if n >= 4:
        rem = lambda a, b: [x for x in labels if x not in (a, b)]
        for i in range(n):
            for j in range(i + 1, n):
                A, B = labels[i], labels[j]
                for C in rem(A, B):
                    for R in rem(A, B):
                        if C == R: continue
                        for ka, kb in ((2, 2), (3, 2), (3, 3), (4, 3), (2, 4)):
                            for init in ((0, 0), (1, 0), (0, 1), (2, 0), (0, 2)):
                                inc_a = E.If(_ge(_var("h0"), _const(ka)), _const(ka), _add(_var("h0"), _const(1)))
                                inc_b = E.If(_ge(_var("h1"), _const(kb)), _const(kb), _add(_var("h1"), _const(1)))
                                upd = {A: (inc_a, _var("h1")), B: (_var("h0"), inc_b),
                                       C: (_const(0), _const(0)), R: (_const(0), _const(0))}
                                hs.append(LatentHypothesis("counter_pair_independent", ("h0", "h1"),
                                                           {"h0": "int", "h1": "int"}, init, upd, 5,
                                                           {"inc0": A, "inc1": B, "claim": C, "reset": R, "ka": ka, "kb": kb},
                                                           "independent hidden counter pair"))
    # coupled counter pair: producer / consumer-transfer / flush
    if n >= 3:
        for P in labels:
            for C in labels:
                if C == P: continue
                for F in labels:
                    if F in (P, C): continue
                    for ka, kb in ((2, 3), (3, 2), (3, 3), (4, 3), (2, 4)):
                        for init in ((0, 0), (1, 0), (0, 1), (2, 1), (0, 2)):
                            inc_a = E.If(_ge(_var("h0"), _const(ka)), _const(ka), _add(_var("h0"), _const(1)))
                            dec_a = E.If(_ge(_var("h0"), _const(1)), _sub(_var("h0"), _const(1)), _const(0))
                            inc_b = E.If(_ge(_var("h1"), _const(kb)), _const(kb), _add(_var("h1"), _const(1)))
                            upd = {P: (inc_a, _var("h1")),
                                   C: (dec_a, inc_b),
                                   F: (_const(0), _const(0))}
                            hs.append(LatentHypothesis("counter_pair_coupled", ("h0", "h1"),
                                                       {"h0": "int", "h1": "int"}, init, upd, 5,
                                                       {"produce": P, "consume": C, "flush": F, "ka": ka, "kb": kb},
                                                       "coupled producer/consumer hidden counters"))
    return hs


def extended_parameter_counter_hypotheses(labels: Sequence[str]) -> List[LatentHypothesis]:
    """Extend generic counter parameter/initial ranges (larger caps, initial 3)."""
    labels = list(labels); hs: List[LatentHypothesis] = []
    for I in labels:
        for R in labels:
            if I == R: continue
            # unbounded counter with initial 3 (generic range extension)
            hs.append(LatentHypothesis("counter_inc_reset", ("h0",), {"h0": "int"}, (3,),
                                       {I: (_add(_var("h0"), _const(1)),), R: (_const(0),)}, 2,
                                       {"inc": I, "reset": R}, "extended-initial counter"))
            for cap in (5, 6, 8):
                inc = E.If(_ge(_var("h0"), _const(cap)), _const(cap), _add(_var("h0"), _const(1)))
                for init in (0, 1, 2):
                    hs.append(LatentHypothesis("counter_inc_cap_reset", ("h0",), {"h0": "int"}, (init,),
                                               {I: (inc,), R: (_const(0),)}, 3,
                                               {"inc": I, "reset": R, "cap": cap},
                                               "extended-capacity bounded counter"))
    return hs



def history_last2_hypotheses(labels: Sequence[str]) -> List[LatentHypothesis]:
    """Residual-selected generic last-two-actions predictive state."""
    labels = list(labels); n = len(labels)
    upd = {}
    for i, lab in enumerate(labels):
        upd[lab] = (_const(i + 1), _var("h0"))
    return [LatentHypothesis("history_last2", ("h0", "h1"), {"h0": "int", "h1": "int"},
                             (0, 0), upd, 4, {"code_last_two": n},
                             "last two action codes predictive state")]


def generate_hypotheses25(labels: Sequence[str], include_psr: bool = True,
                          include_hybrid: bool = True, include_extended_params: bool = True,
                          include_residual_last2: bool = False) -> List[LatentHypothesis]:
    hs = list(generate_hypotheses24(list(labels), include_psr=include_psr, include_extra=True))
    if include_extended_params:
        hs.extend(extended_parameter_counter_hypotheses(labels))
    if include_hybrid:
        hs.extend(hybrid_hypotheses(labels))
    if include_residual_last2:
        hs.extend(history_last2_hypotheses(labels))
    return hs
