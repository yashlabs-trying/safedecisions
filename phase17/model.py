"""Executable learned world model, compact rules and Graph IR compilation."""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import expr as E
from .evidence import EvidenceRecord
from .learner import ExpressionSynthesizer, FitResult, _complexity, infer_types, synthesize_expression


@dataclass
class ActionRule:
    label: str
    precondition: E.Expr
    effects: Dict[str, E.Expr] = field(default_factory=dict)
    evidence_ids: Tuple[str, ...] = ()
    version: str = "v1"
    status: str = "SUPPORTED_WITHIN_SCOPE"
    assumptions: Tuple[str, ...] = ()
    applicability: Dict[str, Any] = field(default_factory=dict)
    validation_scope: Dict[str, Any] = field(default_factory=dict)
    alternatives: Dict[str, List[E.Expr]] = field(default_factory=dict)
    id: str = ""

    def __post_init__(self):
        if not self.id:
            payload = self.label + "|" + E.render(self.precondition) + "|" + "|".join(
                f"{k}={E.render(v)}" for k, v in sorted(self.effects.items())
            )
            self.id = "rule:" + hashlib.sha256(payload.encode()).hexdigest()[:16]

    def has_unresolved_alternatives(self) -> bool:
        return bool(self.alternatives)


@dataclass
class LearnedWorldModel:
    name: str
    env_id: str
    var_names: List[str]
    var_types: Dict[str, str]
    initial: Tuple[Any, ...]
    derived_rules: Dict[str, E.Expr]
    derived_order: List[str]
    actions: Dict[str, ActionRule]
    reward_expr: Optional[E.Expr]
    termination_expr: Optional[E.Expr]
    invariant_exprs: List[E.Expr]
    evidence_ids: Tuple[str, ...] = ()
    version: str = "v1"
    status: str = "SUPPORTED_WITHIN_SCOPE"
    unresolved: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    _compiled_state_effects: Dict[str, Dict[str, Any]] = field(default_factory=dict, repr=False)
    _compiled_pre: Dict[str, Any] = field(default_factory=dict, repr=False)
    _compiled_derived: Dict[str, Any] = field(default_factory=dict, repr=False)
    _compiled_reward: Any = field(default=None, repr=False)
    _compiled_term: Any = field(default=None, repr=False)
    _compiled_invariants: List[Any] = field(default_factory=list, repr=False)

    def compile_python(self):
        self._compiled_pre = {k: E.compile_py(v.precondition) for k, v in self.actions.items()}
        self._compiled_state_effects = {
            k: {t: E.compile_py(x) for t, x in v.effects.items()} for k, v in self.actions.items()
        }
        self._compiled_derived = {k: E.compile_py(v) for k, v in self.derived_rules.items()}
        self._compiled_reward = E.compile_py(self.reward_expr) if self.reward_expr is not None else None
        self._compiled_term = E.compile_py(self.termination_expr) if self.termination_expr is not None else None
        self._compiled_invariants = [E.compile_py(x) for x in self.invariant_exprs]

    def _env(self, state: Sequence[Any]) -> Dict[str, Any]:
        return {n: state[i] for i, n in enumerate(self.var_names)}

    def step(self, state: Sequence[Any], label: str):
        from .interaction import Outcome

        state = tuple(state)
        env = self._env(state)
        rule = self.actions.get(label)
        if rule is None:
            return Outcome(state=state, accepted=False, error="unknown action")
        try:
            pre = bool(self._compiled_pre[label](env))
        except Exception as exc:
            return Outcome(state=state, accepted=False, error=f"precondition error: {exc}")
        if not pre:
            return Outcome(
                state=state,
                accepted=False,
                reward=self._reward_from_state(state),
                terminated=self._term_from_state(state),
                invariants=self._invariants_from_state(state),
                error="precondition false",
            )
        vals = list(state)
        for target, fn in self._compiled_state_effects[label].items():
            try:
                vals[self.var_names.index(target)] = fn(env)
            except Exception as exc:
                return Outcome(state=state, accepted=False, error=f"effect error: {exc}")
        # Recompute derived variables in topological order from the post-effect state.
        d_env = self._env(vals)
        for d in self.derived_order:
            try:
                vals[self.var_names.index(d)] = self._compiled_derived[d](d_env)
                d_env[d] = vals[self.var_names.index(d)]
            except Exception as exc:
                return Outcome(state=tuple(vals), accepted=True, error=f"derived error: {exc}")
        nxt = tuple(vals)
        return Outcome(
            state=nxt,
            accepted=True,
            reward=self._reward_from_state(nxt),
            terminated=self._term_from_state(nxt),
            invariants=self._invariants_from_state(nxt),
        )

    def _reward_from_state(self, state):
        if self._compiled_reward is None:
            return 0.0
        return self._compiled_reward(self._env(state))

    def _term_from_state(self, state):
        if self._compiled_term is None:
            return False
        return bool(self._compiled_term(self._env(state)))

    def _invariants_from_state(self, state):
        env = self._env(state)
        return tuple(bool(fn(env)) for fn in self._compiled_invariants)

    def compile_graph_ir(self, version: int = 1) -> Dict[str, Any]:
        variables = []
        for i, name in enumerate(self.var_names):
            item = {"name": name, "type": self.var_types[name]}
            if name in self.derived_rules:
                item["kind"] = "derived"
                item["default"] = self.initial[i]
            else:
                item["kind"] = "state"
                item["default"] = self.initial[i]
            variables.append(item)
        rules = [
            {"target": target, "expr": E.render(expr), "provenance": "phase17_python_synthesis"}
            for target, expr in self.derived_rules.items()
        ]
        actions = []
        for label, rule in sorted(self.actions.items()):
            pre = [] if E.is_const(rule.precondition, True) else [E.render(rule.precondition)]
            effects = [
                {"target": target, "value": E.render(expr)}
                for target, expr in sorted(rule.effects.items())
            ]
            actions.append({"name": label, "pre": pre, "effects": effects, "cost": 1})
        spec = {
            "name": self.name,
            "version": version,
            "variables": variables,
            "rules": rules,
            "actions": actions,
            "invariants": [E.render(x) for x in self.invariant_exprs],
            "terminations": [E.render(self.termination_expr)] if self.termination_expr is not None else [],
            "horizon": 10000,
        }
        if self.reward_expr is not None:
            spec["reward"] = E.render(self.reward_expr)
        return spec

    def to_rule_json(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "environment": self.env_id,
            "version": self.version,
            "status": self.status,
            "variables": [
                {"name": n, "type": self.var_types[n], "initial": self.initial[i], "derived": n in self.derived_rules}
                for i, n in enumerate(self.var_names)
            ],
            "derived_rules": {k: E.render(v) for k, v in self.derived_rules.items()},
            "actions": {
                label: {
                    "id": r.id,
                    "precondition": E.render(r.precondition),
                    "effects": {k: E.render(v) for k, v in r.effects.items()},
                    "alternatives": {
                        k: [E.render(x) for x in v] for k, v in r.alternatives.items()
                    },
                    "evidence_count": len(r.evidence_ids),
                    "evidence": list(r.evidence_ids[:20]),
                    "status": r.status,
                    "assumptions": list(r.assumptions),
                    "validation_scope": r.validation_scope,
                    "version": r.version,
                }
                for label, r in sorted(self.actions.items())
            },
            "reward": E.render(self.reward_expr) if self.reward_expr is not None else None,
            "termination": E.render(self.termination_expr) if self.termination_expr is not None else None,
            "invariants": [E.render(x) for x in self.invariant_exprs],
            "unresolved": list(self.unresolved),
            "evidence_count": len(self.evidence_ids),
            "metadata": self.metadata,
        }


def _if_depth(e: E.Expr) -> int:
    if e[0] == "if":
        return 1 + max(_if_depth(e[1]), _if_depth(e[2]), _if_depth(e[3]))
    if e[0] in ("not", "neg"):
        return _if_depth(e[1])
    if e[0] in ("const", "var", "param"):
        return 0
    return max(_if_depth(x) for x in e[1:])


def _cycle_nodes(derived: Dict[str, E.Expr]) -> set:
    deps = {d: {v for v in E.variables(expr) if v in derived and v != d} for d, expr in derived.items()}
    nodes = set(derived)
    # Repeatedly peel nodes with no outgoing dependency inside the remaining graph.
    changed = True
    while changed:
        changed = False
        for d in list(nodes):
            if not (deps.get(d, set()) & nodes):
                nodes.remove(d)
                changed = True
    return nodes


def _toposort_derived(derived: Dict[str, E.Expr]) -> Optional[List[str]]:
    deps = {
        d: {v for v in E.variables(expr) if v in derived and v != d}
        for d, expr in derived.items()
    }
    order = []
    state = {}

    def visit(x):
        if state.get(x) == 1:
            return False
        if state.get(x) == 2:
            return True
        state[x] = 1
        for y in deps.get(x, ()):
            if not visit(y):
                return False
        state[x] = 2
        order.append(x)
        return True

    for d in sorted(derived):
        if not visit(d):
            return None
    return order


def _candidate_invariant(var_names, var_types, states) -> E.Expr:
    # Prefer a simple non-tautological predicate that holds on every observed state.
    candidates: List[E.Expr] = []
    numeric = [v for v in var_names if var_types.get(v) in ("int", "real")]
    bools = [v for v in var_names if var_types.get(v) == "bool"]
    for v in numeric:
        vals = [s[var_names.index(v)] for s in states]
        if vals and min(vals) == 0:
            candidates.append(E.Op("ge", E.Var(v), E.const(0)))
    for a, b in itertools.combinations(bools, 2):
        if not any(s[var_names.index(a)] and s[var_names.index(b)] for s in states):
            candidates.append(E.Op("not", E.Op("and", E.Var(a), E.Var(b))))
    for v in numeric:
        idx = var_names.index(v)
        vals = [s[idx] for s in states]
        unique = sorted(set(vals))
        if len(unique) == 2 and unique == [0, 1]:
            candidates.append(E.Op("or", E.Op("eq", E.Var(v), E.const(0)), E.Op("eq", E.Var(v), E.const(1))))
    for cand in candidates:
        fn = E.compile_py(cand)
        try:
            if all(bool(fn({n: s[i] for i, n in enumerate(var_names)})) for s in states):
                return cand
        except Exception:
            continue
    return E.const(True)


import itertools  # placed here to keep the small helper readable


def synthesize_world_model(
    env_id: str,
    initial_state: Sequence[Any],
    labels: Sequence[str],
    evidence: Sequence[EvidenceRecord],
    max_depth: int = 5,
    name: Optional[str] = None,
) -> LearnedWorldModel:
    initial = tuple(initial_state)
    n_vars = len(initial)
    if n_vars == 0:
        raise ValueError("empty observation vector is unsupported")
    var_names = [f"v{i}" for i in range(n_vars)]
    all_states = [initial]
    for rec in evidence:
        all_states.append(tuple(rec.before))
        all_states.append(tuple(rec.after))
    var_types = {}
    for i, name_v in enumerate(var_names):
        t = infer_types(s[i] for s in all_states)
        if t is None:
            raise ValueError(f"unsupported observation type at coordinate {i}")
        var_types[name_v] = t
    evidence_ids = tuple(r.id for r in evidence)
    unresolved: List[str] = []

    def env_of(state):
        return {var_names[i]: state[i] for i in range(n_vars)}

    # ---- derived variable detection -------------------------------------
    derived_candidates: Dict[str, E.Expr] = {}
    all_next_states = [tuple(r.after) for r in evidence]
    # Deduplicate and cap for fast derived-rule fitting; every accepted candidate is
    # verified against the full evidence below.
    unique_next = list(dict.fromkeys(all_next_states))
    sampled_next = unique_next if len(unique_next) <= 90 else unique_next[:: max(1, len(unique_next) // 90)][:90]
    next_states = sampled_next
    for i, d in enumerate(var_names):
        if not next_states:
            break
        others = [v for v in var_names if v != d]
        # Require that d takes more than one value or changes; otherwise keep as state.
        vals = {st[i] for st in next_states}
        if len(vals) <= 1:
            continue
        # Build environment from the *other* variables of the next state.
        ex = [({var_names[j]: st[j] for j in range(n_vars) if j != i}, st[i]) for st in next_states]
        # Dedup envs; require exact function consistency. Keep derived rules simple:
        # deep decision-tree fits on invertible state relations are accidental aliases,
        # not derived state.
        fit = synthesize_expression(others, var_types, ex, var_types[d], max_depth=1, max_candidates=1)
        if fit.fitted and E.size(fit.expr) <= 50 and _if_depth(fit.expr) <= 1:
            # Verify on every observed next state before accepting.
            ok_all = True
            fn = E.compile_py(fit.expr)
            for st in all_next_states:
                env = {var_names[j]: st[j] for j in range(n_vars) if j != i}
                try:
                    if fn(env) != st[i]:
                        ok_all = False; break
                except Exception:
                    ok_all = False; break
            if ok_all:
                derived_candidates[d] = fit.expr
    # Remove dependency cycles deterministically, touching only nodes in a cycle.
    while derived_candidates:
        order = _toposort_derived(derived_candidates)
        if order is not None:
            break
        cycle = _cycle_nodes(derived_candidates)
        if not cycle:
            break
        drop = sorted(cycle, key=lambda k: (E.size(derived_candidates[k]), k))[-1]
        derived_candidates.pop(drop)
    derived_rules = derived_candidates
    derived_order = _toposort_derived(derived_rules) or []
    state_vars = [v for v in var_names if v not in derived_rules]

    # ---- preconditions and effects --------------------------------------
    by_label: Dict[str, List[EvidenceRecord]] = {l: [] for l in labels}
    for rec in evidence:
        if rec.action is not None:
            by_label.setdefault(rec.action, []).append(rec)
    actions: Dict[str, ActionRule] = {}
    for label in labels:
        recs = by_label.get(label, [])
        pre_examples = [(env_of(tuple(r.before)), bool(r.accepted)) for r in recs]
        if not pre_examples:
            pre_expr = E.const(True)
            pre_alts: List[E.Expr] = []
            pre_ids: Tuple[str, ...] = ()
        else:
            fit = synthesize_expression(var_names, var_types, pre_examples, "bool", max_depth=max_depth, max_candidates=4)
            if not fit.fitted:
                unresolved.append(f"precondition:{label}:{fit.reason}")
                pre_expr = E.const(True)
                pre_alts = []
            else:
                pre_expr = fit.expr
                pc = _complexity(pre_expr)
                pre_alts = [a for a in fit.alternatives if _complexity(a) <= pc + 2]
            pre_ids = tuple(r.id for r in recs)
        accepted = [r for r in recs if r.accepted]
        effects: Dict[str, E.Expr] = {}
        alternatives: Dict[str, List[E.Expr]] = {}
        for sv in state_vars:
            idx = var_names.index(sv)
            if not accepted:
                continue
            changed = any(tuple(r.after)[idx] != tuple(r.before)[idx] for r in accepted)
            if not changed:
                continue
            ex = [(env_of(tuple(r.before)), tuple(r.after)[idx]) for r in accepted]
            fit = synthesize_expression(
                var_names, var_types, ex, var_types[sv], max_depth=max_depth, max_candidates=3
            )
            if not fit.fitted:
                unresolved.append(f"effect:{label}:{sv}:{fit.reason}")
                continue
            effects[sv] = fit.expr
            ec = _complexity(fit.expr)
            kept = [a for a in fit.alternatives if _complexity(a) <= ec + 2]
            if kept:
                alternatives[sv] = kept
        if pre_alts:
            alternatives["__precondition__"] = pre_alts
        actions[label] = ActionRule(
            label=label,
            precondition=pre_expr,
            effects=effects,
            evidence_ids=pre_ids,
            status="UNKNOWN" if any(u.startswith(f"effect:{label}:") or u.startswith(f"precondition:{label}:") for u in unresolved) else "SUPPORTED_WITHIN_SCOPE",
            assumptions=("deterministic transitions", "stationary environment within validated scope"),
            applicability={"observed_states": len({tuple(r.before) for r in recs})},
            validation_scope={"evidence_records": len(recs), "accepted": len(accepted)},
            alternatives=alternatives,
        )

    # ---- reward / termination ------------------------------------------
    reward_expr = None
    term_expr = None
    inv_exprs: List[E.Expr] = []
    if evidence:
        r_examples = [(env_of(tuple(r.after)), r.reward) for r in evidence]
        r_type = infer_types(y for _, y in r_examples)
        if r_type in ("int", "real"):
            fit = synthesize_expression(var_names, var_types, r_examples, r_type, max_depth=max_depth, max_candidates=2)
            if fit.fitted:
                reward_expr = fit.expr
            else:
                unresolved.append(f"reward:{fit.reason}")
        elif r_type == "bool":
            fit = synthesize_expression(var_names, var_types, r_examples, "bool", max_depth=max_depth, max_candidates=2)
            if fit.fitted:
                reward_expr = E.If(fit.expr, E.const(1.0), E.const(0.0))
        t_examples = [(env_of(tuple(r.after)), bool(r.terminated)) for r in evidence]
        fit = synthesize_expression(var_names, var_types, t_examples, "bool", max_depth=max_depth, max_candidates=2)
        if fit.fitted:
            term_expr = fit.expr
        else:
            unresolved.append(f"termination:{fit.reason}")
        inv_count = len(evidence[0].invariants)
        for i in range(inv_count):
            inv_exprs.append(_candidate_invariant(var_names, var_types, all_next_states or [initial]))

    model = LearnedWorldModel(
        name=name or f"learned_{env_id}",
        env_id=env_id,
        var_names=var_names,
        var_types=var_types,
        initial=initial,
        derived_rules=derived_rules,
        derived_order=derived_order,
        actions=actions,
        reward_expr=reward_expr,
        termination_expr=term_expr,
        invariant_exprs=inv_exprs,
        evidence_ids=evidence_ids,
        status="UNKNOWN" if unresolved else "SUPPORTED_WITHIN_SCOPE",
        unresolved=unresolved,
        metadata={
            "labels": list(labels),
            "derived_detected": sorted(derived_rules),
            "state_variables": state_vars,
            "rule_families": _classify_rule_families(derived_rules, actions),
        },
    )
    model.compile_python()
    return model


def _classify_rule_families(derived: Dict[str, E.Expr], actions: Dict[str, ActionRule]) -> List[str]:
    fams = set()
    exprs = list(derived.values())
    for r in actions.values():
        exprs.append(r.precondition)
        exprs.extend(r.effects.values())
    for e in exprs:
        r = E.render(e)
        if " + 1" in r or " - 1" in r:
            fams.add("increment/decrement")
        if "if " in r:
            fams.add("conditional")
        if "+" in r:
            fams.add("sum/dependency")
        if "!" in r or "&&" in r or "||" in r:
            fams.add("boolean/guard")
        if ">=" in r or "<=" in r or ">" in r or "<" in r:
            fams.add("threshold/comparison")
        if "*" in r:
            fams.add("arithmetic")
        if re.search(r"\btrue\b|\bfalse\b", r):
            fams.add("assignment")
    return sorted(fams)


class UnknownModel:
    """Explicit UNKNOWN result when observations exceed the supported rule language."""

    def __init__(self, env_id: str, reason: str, metadata: Optional[Dict[str, Any]] = None):
        self.name = f"unknown_{env_id}"
        self.env_id = env_id
        self.status = "UNKNOWN"
        self.unresolved = [reason]
        self.evidence_ids = ()
        self.version = "unknown"
        self.var_names: List[str] = []
        self.var_types: Dict[str, str] = {}
        self.derived_rules: Dict[str, E.Expr] = {}
        self.derived_order: List[str] = []
        self.actions: Dict[str, ActionRule] = {}
        self.reward_expr = None
        self.termination_expr = None
        self.invariant_exprs: List[E.Expr] = []
        self.metadata = dict(metadata or {})
        self.metadata["reason"] = reason

    def compile_python(self):
        return None

    def step(self, state, label):
        raise RuntimeError(f"UNKNOWN model cannot predict: {self.unresolved}")

    def compile_graph_ir(self, version: int = 1):
        raise RuntimeError(f"UNKNOWN model cannot compile: {self.unresolved}")

    def to_rule_json(self):
        return {
            "name": self.name,
            "environment": self.env_id,
            "status": "UNKNOWN",
            "unresolved": list(self.unresolved),
            "rules": {},
            "evidence_count": 0,
        }
