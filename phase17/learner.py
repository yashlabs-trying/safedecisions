"""Component C/F/G: deterministic compact-rule discovery and synthesis.

Given observed transitions, synthesize inspectable expressions over a tiny typed AST.
No global state enumeration is required and no generated code is executed. Candidate
expressions are evaluated only through the restricted evaluator in expr.py or the
existing Rust Graph IR engine.
"""

from __future__ import annotations

import itertools
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import expr as E


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    return a == b


def _val_type(v: Any) -> Optional[str]:
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "real"
    return None


def infer_types(values: Iterable[Any]) -> Optional[str]:
    types = set()
    for v in values:
        t = _val_type(v)
        if t is None:
            return None
        types.add(t)
    if not types:
        return None
    if types == {"bool"}:
        return "bool"
    if types <= {"int"}:
        return "int"
    if types <= {"int", "float", "real"}:
        return "real"
    if types <= {"bool", "int"}:
        return "int"
    return None


def _coerce_numeric(v: Any) -> Any:
    if isinstance(v, bool):
        return int(v)
    return v


def _complexity(e: E.Expr) -> int:
    """Inductive-bias preference: direct boolean structure before comparisons/arithmetic."""
    tag = e[0]
    if tag in ("const", "var", "param"):
        return 1
    if tag in ("not", "neg"):
        return 1 + _complexity(e[1])
    if tag == "if":
        return 2 + _complexity(e[1]) + _complexity(e[2]) + _complexity(e[3])
    pen = 0
    if tag in ("eq", "ne", "lt", "le", "gt", "ge"):
        pen = 2
    elif tag in ("and", "or", "imp"):
        pen = 0
    elif tag == "mul":
        pen = 2
    elif tag in ("div", "mod"):
        pen = 3
    return pen + 1 + sum(_complexity(x) for x in e[1:])


@dataclass
class FitResult:
    expr: E.Expr
    alternatives: List[E.Expr] = field(default_factory=list)
    fitted: bool = True
    reason: Optional[str] = None


class ExpressionSynthesizer:
    """Bounded bottom-up synthesis plus decision-tree fallback."""

    def __init__(
        self,
        variable_names: Sequence[str],
        variable_types: Dict[str, str],
        examples: List[Tuple[Dict[str, Any], Any]],
        target_type: str,
        max_depth: int = 5,
        max_candidates: int = 3,
    ):
        self.variable_names = list(variable_names)
        self.variable_types = dict(variable_types)
        self.examples = [(dict(env), y) for env, y in examples]
        self.target_type = target_type
        self.max_depth = max_depth
        self.max_candidates = max_candidates
        self.envs = [e for e, _ in self.examples]
        self.ys = [y for _, y in self.examples]
        self.n = len(self.examples)
        self._inconsistent = False
        self._predicates: Optional[List[Tuple[E.Expr, List[bool]]]] = None
        self._numeric_candidates: Optional[List[Tuple[E.Expr, List[Any]]]] = None
        self._dedup_features()
        self._prepare()

    def _dedup_features(self):
        seen = {}
        new_ex = []
        for env, y in self.examples:
            key = tuple((k, _val_type(env[k]), env[k]) for k in sorted(env))
            if key in seen:
                if not _same(seen[key], y):
                    self._inconsistent = True
                continue
            seen[key] = y
            new_ex.append((env, y))
        if self._inconsistent:
            self.examples = []
            self.envs = []
            self.ys = []
            self.n = 0
        else:
            self.examples = new_ex
            self.envs = [e for e, _ in new_ex]
            self.ys = [y for _, y in new_ex]
            self.n = len(new_ex)

    def _prepare(self):
        if self._inconsistent:
            return
        self.numeric_vars = [v for v in self.variable_names if self.variable_types.get(v) in ("int", "real")]
        self.bool_vars = [v for v in self.variable_names if self.variable_types.get(v) == "bool"]
        self.constants = set()
        for env, y in self.examples:
            if isinstance(y, (int, float)) and not isinstance(y, bool):
                self.constants.add(y)
            for v in self.numeric_vars:
                val = env[v]
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    self.constants.add(val)
        self.constants.update({0, 1, -1, 2, 3, 4, 5})
        self.constants = sorted(
            [c for c in self.constants if isinstance(c, (int, float)) and abs(c) <= 100000],
            key=lambda x: (abs(x), x),
        )[:16]
        self.int_constants = [int(c) for c in self.constants if float(c).is_integer()]

    # ------------------------------------------------------------ candidate terms
    def _eval_term(self, expr: E.Expr) -> List[Any]:
        fn = E.compile_py(expr)
        out = []
        for env in self.envs:
            try:
                out.append(fn(env))
            except Exception:
                out.append(("__error__",))
        return out

    def _mask_equals_target(self, values: List[Any]) -> Optional[int]:
        if len(values) != self.n:
            return 0
        mask = 0
        ok = True
        for i, (v, y) in enumerate(zip(values, self.ys)):
            if _same(v, y):
                mask |= 1 << i
            else:
                ok = False
        return mask

    def _simple_numeric_expressions(self, extended: bool = False) -> List[E.Expr]:
        terms: List[E.Expr] = []
        for c in self.constants:
            terms.append(E.const(c))
        for v in self.numeric_vars:
            terms.append(E.Var(v))
            for c in self.int_constants:
                if c != 0:
                    terms.append(E.Op("add", E.Var(v), E.const(c)))
                    terms.append(E.Op("sub", E.Var(v), E.const(c)))
                    terms.append(E.Op("mul", E.Var(v), E.const(c)))
            if self.target_type == "real":
                pass
        for b in self.bool_vars:
            if self.target_type == "int":
                terms.append(E.If(E.Var(b), E.const(1), E.const(0)))
        # Pairwise add/sub and observed difference-derived terms.
        for a, b in itertools.combinations(self.numeric_vars, 2):
            terms.append(E.Op("add", E.Var(a), E.Var(b)))
            terms.append(E.Op("sub", E.Var(a), E.Var(b)))
            terms.append(E.Op("sub", E.Var(b), E.Var(a)))
            terms.append(E.Op("mul", E.Var(a), E.Var(b)))
        # Observed affine copies: y - v is constant across examples.
        for v in self.numeric_vars:
            diffs = []
            for env, y in self.examples:
                val = env[v]
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    d = y - val
                    if isinstance(d, (int, float)) and not isinstance(d, bool):
                        diffs.append(d)
            if len(diffs) == self.n and diffs:
                d0 = diffs[0]
                if all(_same(d, d0) for d in diffs):
                    if d0 == 0:
                        pass
                    else:
                        terms.append(E.Op("add", E.Var(v), E.const(d0)))
                        terms.append(E.Op("sub", E.const(d0), E.Var(v)) if False else E.Op("add", E.Var(v), E.const(d0)))
            # Multiplicative constant: y == c * v.
            ratios = []
            for env, y in self.examples:
                val = env[v]
                if val and isinstance(val, (int, float)) and not isinstance(val, bool):
                    ratios.append(y / val)
            if len(ratios) == self.n and ratios:
                r0 = ratios[0]
                if all(abs(r - r0) < 1e-9 for r in ratios) and abs(r0 - round(r0)) < 1e-9 and 0 < r0 <= 16:
                    terms.append(E.Op("mul", E.Var(v), E.const(int(round(r0)))))
        # Sums of subsets of numeric vars and bool indicators (bounded).
        additive = [E.Var(v) for v in self.numeric_vars]
        if self.target_type == "int":
            additive += [E.If(E.Var(b), E.const(1), E.const(0)) for b in self.bool_vars]
        if len(additive) <= 10:
            for k in range(1, min(4, len(additive)) + 1):
                for subset in itertools.combinations(additive, k):
                    acc = subset[0]
                    for term in subset[1:]:
                        acc = E.Op("add", acc, term)
                    terms.append(acc)
        elif self.numeric_vars:
            # Large-state case: only pairwise sums beyond singles to stay bounded.
            for k in (1, 2, 3):
                for subset in itertools.combinations(additive[:12], k):
                    acc = subset[0]
                    for term in subset[1:]:
                        acc = E.Op("add", acc, term)
                    terms.append(acc)
        if extended and self.target_type == "int" and self.bool_vars:
            # Indicators for simple boolean conjunctions and their pairwise sums
            # (e.g. count(exists && !writable)).
            lits_b = []
            for b in self.bool_vars:
                lits_b.append(E.Var(b))
                lits_b.append(E.Op("not", E.Var(b)))
            conj = []
            if len(lits_b) <= 10:
                for a, b in itertools.combinations(lits_b, 2):
                    if E.render(a) == E.render(b):
                        continue
                    conj.append(E.If(E.Op("and", a, b), E.const(1), E.const(0)))
            terms.extend(conj)
            pair_conj = conj if len(conj) <= 32 else conj[:32]
            for a, b in itertools.combinations(pair_conj, 2):
                terms.append(E.Op("add", a, b))
            if len(conj) <= 12:
                for a, b, c in itertools.combinations(conj, 3):
                    terms.append(E.Op("add", E.Op("add", a, b), c))
        # Deduplicate by structural render.
        seen = set()
        out = []
        for t in terms:
            key = E.render(t)
            if key not in seen:
                seen.add(key)
                out.append(t)
        return out

    def _simple_bool_expressions(self) -> List[E.Expr]:
        exprs: List[E.Expr] = [E.const(True), E.const(False)]
        for b in self.bool_vars:
            exprs.append(E.Var(b))
            exprs.append(E.Op("not", E.Var(b)))
        # Conjunctions/disjunctions of boolean atoms (common guards).
        if len(self.bool_vars) <= 6:
            lits = []
            for b in self.bool_vars:
                lits.append(E.Var(b))
                lits.append(E.Op("not", E.Var(b)))
            for a, b in itertools.combinations(lits, 2):
                if E.render(a) == E.render(b):
                    continue
                exprs.append(E.Op("and", a, b))
                exprs.append(E.Op("or", a, b))
        # Numeric variable comparisons with constants.
        for v in self.numeric_vars:
            for c in self.int_constants:
                if c in (0, 1, 2, 3, 4, 5, -1) or c in set(self.constants):
                    exprs.append(E.Op("eq", E.Var(v), E.const(c)))
                    exprs.append(E.Op("ne", E.Var(v), E.const(c)))
                    exprs.append(E.Op("lt", E.Var(v), E.const(c)))
                    exprs.append(E.Op("le", E.Var(v), E.const(c)))
                    exprs.append(E.Op("gt", E.Var(v), E.const(c)))
                    exprs.append(E.Op("ge", E.Var(v), E.const(c)))
        # Pairwise numeric comparisons and bounded ratios.
        for a, b in itertools.combinations(self.numeric_vars, 2):
            exprs.append(E.Op("eq", E.Var(a), E.Var(b)))
            exprs.append(E.Op("ne", E.Var(a), E.Var(b)))
            exprs.append(E.Op("lt", E.Var(a), E.Var(b)))
            exprs.append(E.Op("le", E.Var(a), E.Var(b)))
            exprs.append(E.Op("gt", E.Var(a), E.Var(b)))
            exprs.append(E.Op("ge", E.Var(a), E.Var(b)))
            for c in (2, 3):
                exprs.append(E.Op("le", E.Var(a), E.Op("mul", E.const(c), E.Var(b))))
                exprs.append(E.Op("ge", E.Var(a), E.Op("mul", E.const(c), E.Var(b))))
                exprs.append(E.Op("eq", E.Var(a), E.Op("mul", E.const(c), E.Var(b))))
        # Pair sums compared with constants/variables for threshold mechanisms.
        for a, b in itertools.combinations(self.numeric_vars, 2):
            s = E.Op("add", E.Var(a), E.Var(b))
            for c in self.int_constants:
                if c in (0, 1, 2, 3, 4, 5):
                    exprs.append(E.Op("ge", s, E.const(c)))
                    exprs.append(E.Op("gt", s, E.const(c)))
                    exprs.append(E.Op("le", s, E.const(c)))
                    exprs.append(E.Op("lt", s, E.const(c)))
                    exprs.append(E.Op("eq", s, E.const(c)))
        seen = set()
        out = []
        for x in exprs:
            key = E.render(x)
            if key not in seen:
                seen.add(key)
                out.append(x)
        return out

    def _candidate_terms(self, target_type: str) -> List[E.Expr]:
        if self._numeric_candidates is None:
            if target_type == "real":
                return self._simple_numeric_expressions()
            return self._simple_numeric_expressions()
        return self._numeric_candidates

    def _masks(self, exprs: List[E.Expr]) -> List[Tuple[E.Expr, int, List[Any]]]:
        out = []
        seen = set()
        for x in exprs:
            vals = self._eval_term(x)
            mask = self._mask_equals_target(vals)
            if mask:
                # Prefer shorter and dedup by value vector.
                sig = tuple((type(v).__name__, v) for v in vals[:12])
                key = (sig, E.render(x))
                if key in seen:
                    continue
                seen.add(key)
                out.append((x, mask, vals))
        return out

    # ------------------------------------------------------------ public entry
    def fit(self) -> FitResult:
        if self._inconsistent:
            return FitResult(E.const(False), [], False, "contradictory observations for same features")
        if self.n == 0:
            return FitResult(E.const(False), [], False, "no observations")
        if self.target_type == "bool":
            return self._fit_bool()
        return self._fit_numeric()

    def _fit_numeric(self) -> FitResult:
        full = (1 << self.n) - 1
        exact = []
        for extended in (False, True):
            terms = self._simple_numeric_expressions(extended=extended)
            masks = self._masks(terms)
            exact = [(_complexity(x), E.size(x), E.render(x), x) for x, m, _ in masks if m == full]
            if exact:
                break
        exact.sort(key=lambda t: (t[0], t[1], t[2]))
        if exact:
            primary = exact[0][3]
            alts = []
            seen = {E.render(primary)}
            for _, _, _, x in exact[1:]:
                if E.render(x) not in seen:
                    seen.add(E.render(x))
                    alts.append(x)
                    if len(alts) >= self.max_candidates - 1:
                        break
            return FitResult(primary, alts, True)

        # Decision-tree fallback.
        tree = self._fit_tree(full, self.max_depth)
        if tree is not None:
            return FitResult(tree, [], True)
        return FitResult(E.const(0), [], False, "no expression within bounded class")

    def _fit_bool(self) -> FitResult:
        full = (1 << self.n) - 1
        pos_mask = 0
        for i, y in enumerate(self.ys):
            if bool(y):
                pos_mask |= 1 << i
        neg_mask = full ^ pos_mask
        exprs = self._simple_bool_expressions()
        # Evaluate all boolean expressions and collect exact candidates.
        vals_map = []
        seen = set()
        for x in exprs:
            render_key = E.render(x)
            if render_key in seen:
                continue
            seen.add(render_key)
            vals = self._eval_term(x)
            mask = 0
            good = True
            sig = []
            for i, v in enumerate(vals):
                try:
                    b = bool(v)
                except Exception:
                    good = False
                    break
                sig.append(b)
                if b:
                    mask |= 1 << i
            if not good:
                continue
            vals_map.append((x, mask, tuple(sig)))
            if mask == pos_mask:
                # direct exact formula; still look for a compact DNF alternative
                pass
        exact = [(_complexity(x), E.size(x), E.render(x), x) for x, m, _ in vals_map if m == pos_mask]
        # DNF of pure conjunction terms over literals.
        lits = []
        for x, mask, _ in vals_map:
            if mask == 0 or mask == full:
                continue
            lits.append((x, mask))
            lits.append((E.Op("not", x), full ^ mask))
        # Dedup literals by mask, keeping smaller expression.
        by_mask = {}
        for x, m in lits:
            if m not in by_mask or E.size(x) < E.size(by_mask[m][0]):
                by_mask[m] = (x, m)
        # Keep pure literals and compact boolean literals before coverage-heavy
        # comparisons; otherwise spurious high-coverage predicates crowd out the
        # actual guard variables (e.g. !exists || writable).
        def lit_key(z):
            x, m = z
            pure = 0 if (m & neg_mask) == 0 and (m & pos_mask) else 1
            bool_var = 0 if x[0] == "var" or (x[0] == "not" and x[1][0] == "var") else 1
            return (pure, bool_var, E.size(x), -bin(m & pos_mask).count("1"))

        lits = sorted(by_mask.values(), key=lit_key)[:60]
        pure_terms = []
        # single literals
        for x, m in lits:
            if (m & neg_mask) == 0 and (m & pos_mask):
                pure_terms.append((x, m))
        # pairs
        for (x1, m1), (x2, m2) in itertools.combinations(lits, 2):
            m = m1 & m2
            if (m & neg_mask) == 0 and (m & pos_mask):
                pure_terms.append((E.Op("and", x1, x2), m))
        # triples (bounded)
        for (x1, m1), (x2, m2), (x3, m3) in itertools.combinations(lits[:24], 3):
            m = m1 & m2 & m3
            if (m & neg_mask) == 0 and (m & pos_mask):
                pure_terms.append((E.Op("and", E.Op("and", x1, x2), x3), m))
        # Keep maximal pure terms and greedily cover positives.
        best = None
        uniq_terms = {}
        for x, m in pure_terms:
            key = E.render(x)
            if key not in uniq_terms or E.size(x) < E.size(uniq_terms[key][0]):
                uniq_terms[key] = (x, m)
        pure_terms = sorted(uniq_terms.values(), key=lambda z: (E.size(z[0]), -bin(z[1]).count("1")))
        if pos_mask == 0:
            best = E.const(False)
        else:
            # Greedy set cover with exact final check.
            uncovered = pos_mask
            chosen = []
            while uncovered and len(chosen) <= 6:
                cand = None
                best_gain = 0
                for x, m in pure_terms:
                    gain = bin(m & uncovered).count("1")
                    if gain > best_gain or (gain == best_gain and cand is not None and E.size(x) < E.size(cand[0])):
                        best_gain = gain
                        cand = (x, m)
                if not cand or best_gain == 0:
                    break
                chosen.append(cand)
                uncovered &= ~cand[1]
            if uncovered == 0 and chosen:
                # If one term covers all positives and covers no negatives, prefer it.
                single = [c for c in chosen if c[1] == pos_mask]
                if single:
                    best = single[0][0]
                else:
                    best = chosen[0][0]
                    for x, _ in chosen[1:]:
                        best = E.Op("or", best, x)
        candidates = []
        if best is not None:
            candidates.append((_complexity(best), E.size(best), E.render(best), best))
        candidates.extend(exact)
        candidates.sort(key=lambda t: (t[0], t[1], t[2]))
        if candidates:
            primary = candidates[0][3]
            alts = []
            seen_c = {E.render(primary)}
            for _, _, _, x in candidates[1:]:
                if E.render(x) not in seen_c:
                    seen_c.add(E.render(x))
                    alts.append(x)
                    if len(alts) >= self.max_candidates - 1:
                        break
            return FitResult(primary, alts, True)
        tree = self._fit_tree(full, self.max_depth)
        if tree is not None:
            return FitResult(tree, [], True)
        return FitResult(E.const(False), [], False, "no boolean expression within bounded class")

    # ------------------------------------------------------------ decision tree
    def _predicates_for_tree(self) -> List[Tuple[E.Expr, int]]:
        if self._predicates is None:
            preds = []
            bool_exprs = self._simple_bool_expressions()
            seen = set()
            for x in bool_exprs:
                if E.size(x) > 12:
                    continue
                vals = self._eval_term(x)
                mask = 0
                ok = True
                for i, v in enumerate(vals):
                    try:
                        if bool(v):
                            mask |= 1 << i
                    except Exception:
                        ok = False
                        break
                if not ok or mask == 0 or mask == (1 << self.n) - 1:
                    continue
                key = mask
                if key in seen:
                    continue
                seen.add(key)
                preds.append((x, mask))
            # Prefer simple predicates.
            preds.sort(key=lambda z: (E.size(z[0]), E.render(z[0])))
            self._predicates = preds[:240]
        return self._predicates

    def _fit_tree(self, subset: int, depth: int, budget: Optional[List[int]] = None) -> Optional[E.Expr]:
        if budget is None:
            budget = [2000]
        # Try direct simple fit on subset.
        if self.target_type == "bool":
            if subset == 0:
                return E.const(False)
            # A constant true/false may already fit the subset.
            ys = [self.ys[i] for i in range(self.n) if subset & (1 << i)]
            if all(bool(y) for y in ys):
                # Still prefer a predicate-driven structure only if the subset is not all positives globally.
                return E.const(True)
            if not any(bool(y) for y in ys):
                return E.const(False)
            simple = self._simple_bool_expressions()
            for x in sorted(simple, key=E.size):
                vals = self._eval_term(x)
                if all(bool(vals[i]) == bool(self.ys[i]) for i in range(self.n) if subset & (1 << i)):
                    return x
        else:
            terms = self._simple_numeric_expressions()
            terms = sorted(terms, key=E.size)
            # Limit term checks for subsets by using observed values.
            for x in terms:
                vals = self._eval_term(x)
                if all(_same(vals[i], self.ys[i]) for i in range(self.n) if subset & (1 << i)):
                    return x
        if depth <= 0 or budget[0] <= 0:
            return None
        budget[0] -= 1
        # Choose candidate predicates by balance / separation.
        candidates = []
        for x, mask in self._predicates_for_tree():
            s1 = subset & mask
            s0 = subset & ~mask
            if s1 == 0 or s0 == 0:
                continue
            # Score by balance and purity of target split.
            n1, n0 = bin(s1).count("1"), bin(s0).count("1")
            if self.target_type == "bool":
                p1 = sum(1 for i in range(self.n) if (s1 & (1 << i)) and bool(self.ys[i]))
                p0 = sum(1 for i in range(self.n) if (s0 & (1 << i)) and bool(self.ys[i]))
                purity = abs(p1 / n1 - p0 / n0)
            else:
                # Prefer splits whose branch value distributions differ.
                v1 = {self.ys[i] for i in range(self.n) if s1 & (1 << i)}
                v0 = {self.ys[i] for i in range(self.n) if s0 & (1 << i)}
                purity = len(v1 ^ v0) + (0.5 if len(v1) < len(v0) else 0)
            score = (-purity, abs(n1 - n0), E.size(x))
            candidates.append((score, x, s1, s0))
        candidates.sort(key=lambda z: z[0])
        for _, pred, s1, s0 in candidates[:18]:
            budget[0] -= 1
            t = self._fit_tree(s1, depth - 1, budget)
            if t is None:
                continue
            f = self._fit_tree(s0, depth - 1, budget)
            if f is None:
                continue
            return E.If(pred, t, f)
        return None


def synthesize_expression(
    variable_names: Sequence[str],
    variable_types: Dict[str, str],
    examples: List[Tuple[Dict[str, Any], Any]],
    target_type: str,
    max_depth: int = 5,
    max_candidates: int = 3,
) -> FitResult:
    syn = ExpressionSynthesizer(
        variable_names, variable_types, examples, target_type, max_depth=max_depth, max_candidates=max_candidates
    )
    return syn.fit()
