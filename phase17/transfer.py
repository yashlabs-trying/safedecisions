"""Component J: individual reusable mechanism library and conservative transfer."""

from __future__ import annotations

import copy
import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import expr as E
from .adapters import AdapterHypothesis, adapter_from_model, audit_adapter
from .model import ActionRule, LearnedWorldModel


@dataclass
class Mechanism:
    id: str
    kind: str
    rule: Dict[str, Any]
    applicability_conditions: Dict[str, Any]
    required_observations: List[str]
    dependencies: List[str]
    supporting_evidence: List[str]
    validation_scope: Dict[str, Any]
    version: str = "v1"
    invalidation_conditions: List[str] = field(default_factory=lambda: ["counterexample to rule", "structural or semantic environment change"])

    def __post_init__(self):
        if not self.id:
            sig = self.kind + "|" + repr(sorted(self.applicability_conditions.items(), key=lambda x: x[0])) + "|" + repr(self.rule)
            self.id = "mech:" + hashlib.sha256(sig.encode()).hexdigest()[:16]

    def to_dict(self):
        return {
            "id": self.id,
            "kind": self.kind,
            "rule": self.rule,
            "applicability_conditions": self.applicability_conditions,
            "required_observations": list(self.required_observations),
            "dependencies": list(self.dependencies),
            "supporting_evidence": list(self.supporting_evidence[:12]),
            "validation_scope": self.validation_scope,
            "version": self.version,
            "invalidation_conditions": list(self.invalidation_conditions),
        }


class RuleLibrary:
    def __init__(self):
        self.mechanisms: Dict[str, Mechanism] = {}

    def add(self, m: Mechanism):
        self.mechanisms[m.id] = m

    def extract_from_model(self, model: LearnedWorldModel) -> List[Mechanism]:
        added = []
        for label, rule in model.actions.items():
            deps = sorted(
                set().union(*[E.variables(x) for x in [rule.precondition, *rule.effects.values()]])
                if (rule.effects or True)
                else set()
            )
            m = Mechanism(
                id="",
                kind="action_transition",
                rule={
                    "action": label,
                    "precondition": E.render(rule.precondition),
                    "effects": {k: E.render(v) for k, v in sorted(rule.effects.items())},
                    "precondition_ast": rule.precondition,
                    "effects_ast": dict(rule.effects),
                },
                applicability_conditions={
                    "action_schema": label,
                    "variable_types": {v: model.var_types[v] for v in deps if v in model.var_types},
                    "variable_signature": list(deps),
                    "derived_dependencies": [d for d, ex in model.derived_rules.items() if set(E.variables(ex)) & set(deps)],
                },
                required_observations=["state_before", "action", "accepted", "state_after"],
                dependencies=deps,
                supporting_evidence=list(rule.evidence_ids),
                validation_scope=dict(rule.validation_scope),
                version=rule.version,
            )
            self.add(m)
            added.append(m)
        return added

    def find_compatible(self, action_signature: str, target_types: Dict[str, str]) -> List[Mechanism]:
        out = []
        for m in self.mechanisms.values():
            cond = m.applicability_conditions
            if action_signature == cond.get("action_schema") or action_signature == cond.get("source_action"):
                ok = all(target_types.get(v, t) == t for v, t in cond.get("variable_types", {}).items() if v in target_types)
                if ok:
                    out.append(m)
        return out


class TransferResult:
    def __init__(self, mechanism: Mechanism):
        self.mechanism = mechanism
        self.status = "UNKNOWN"
        self.counterexample: Optional[Dict[str, Any]] = None
        self.probes = 0
        self.restrictions: Dict[str, Any] = {}
        self.candidate_model: Optional[LearnedWorldModel] = None

    def to_dict(self):
        return {
            "mechanism": self.mechanism.id,
            "kind": self.mechanism.kind,
            "status": self.status,
            "probes": self.probes,
            "counterexample": self.counterexample,
            "restrictions": self.restrictions,
        }


def instantiate_mechanism(
    source_model: LearnedWorldModel,
    mechanism: Mechanism,
    var_map: Optional[Dict[str, str]] = None,
    action_map: Optional[Dict[str, str]] = None,
) -> Optional[LearnedWorldModel]:
    """Build a target model hypothesis by mapping entity/variable/action identities."""
    var_map = var_map or {v: v for v in source_model.var_names}
    action_map = action_map or {}
    rule = mechanism.rule
    src_action = rule["action"]
    dst_action = action_map.get(src_action, src_action)

    def map_expr(e: E.Expr) -> E.Expr:
        return E.rename_vars(e, var_map)

    # Validate every referenced variable exists in the target mapping.
    needed = set(E.variables(rule["precondition_ast"]))
    for e in rule["effects_ast"].values():
        needed |= E.variables(e)
    if not needed <= set(var_map):
        return None
    new = copy.deepcopy(source_model)
    # Build a candidate focused on this mechanism by renaming action rule(s); keep
    # other action rules from the mapped model if present in the target skeleton.
    for lab in list(new.actions):
        r = new.actions[lab]
        r.precondition = map_expr(r.precondition)
        for t in list(r.effects):
            r.effects[t] = map_expr(r.effects[t])
            if t in var_map:
                nt = var_map[t]
                if nt != t:
                    r.effects[nt] = r.effects.pop(t)
    for d in list(new.derived_rules):
        new.derived_rules[d] = map_expr(new.derived_rules[d])
    if dst_action != src_action:
        new.actions[dst_action] = new.actions.pop(src_action)
        new.actions[dst_action].label = dst_action
    new.name = f"transferred_{mechanism.id[:8]}"
    new.compile_python()
    return new


def validate_transfer(
    candidate_model: LearnedWorldModel,
    target_environment,
    budget: int = 20,
    seed: int = 0,
    strategy: str = "hybrid",
    mechanism: Optional[Mechanism] = None,
) -> TransferResult:
    mech = mechanism or list(RuleLibrary().extract_from_model(candidate_model))[0]
    res = TransferResult(mech)
    adapter = adapter_from_model(candidate_model, name=res.mechanism.id)
    audit = audit_adapter(adapter, target_environment, strategy=strategy, budget=budget, seed=seed)
    res.candidate_model = candidate_model
    res.probes = audit["probes"]
    res.counterexample = audit["counterexample"]
    if audit["detected"]:
        res.status = "REJECTED_NEGATIVE_TRANSFER"
        res.restrictions = {"reason": "counterexample", "scope": audit["scope"]}
    else:
        res.status = "PROVISIONAL_WITHIN_SCOPE"
        res.restrictions = {"scope": audit["scope"], "universal_equivalence_proven": False}
    return res
