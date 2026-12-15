"""Component D: bounded competing-hypothesis management."""

from __future__ import annotations

import hashlib
import itertools
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from . import expr as E


@dataclass
class Hypothesis:
    id: str
    target: str
    rule: E.Expr
    applicable_conditions: Dict[str, Any] = field(default_factory=dict)
    supporting_evidence: List[str] = field(default_factory=list)
    contradictory_evidence: List[str] = field(default_factory=list)
    assumptions: Tuple[str, ...] = ()
    dependencies: Tuple[str, ...] = ()
    unresolved: Tuple[str, ...] = ()
    version: str = "v1"
    validation_scope: Dict[str, Any] = field(default_factory=dict)
    status: str = "SUPPORTED_WITHIN_SCOPE"

    def __post_init__(self):
        if not self.id:
            sig = self.target + "|" + E.render(self.rule) + "|" + repr(sorted(self.applicable_conditions.items(), key=lambda x: x[0]))
            self.id = "hyp:" + hashlib.sha256(sig.encode()).hexdigest()[:16]

    def predict(self, env: Dict[str, Any]) -> Any:
        return E.evaluate(self.rule, env)

    def record_support(self, evidence_id: str):
        if evidence_id not in self.supporting_evidence:
            self.supporting_evidence.append(evidence_id)

    def record_contradiction(self, evidence_id: str):
        if evidence_id not in self.contradictory_evidence:
            self.contradictory_evidence.append(evidence_id)
        self.status = "CONTRADICTED"


class HypothesisManager:
    """Bounded candidate set per target with canonical dedup and evidence updates."""

    def __init__(self, max_per_target: int = 12, max_total: int = 96):
        self.max_per_target = max_per_target
        self.max_total = max_total
        self.hypotheses: Dict[str, List[Hypothesis]] = {}
        self.eliminated: List[Hypothesis] = []
        self.pruned_count = 0

    def add(self, h: Hypothesis) -> bool:
        bucket = self.hypotheses.setdefault(h.target, [])
        if any(x.id == h.id for x in bucket):
            return False
        if len(bucket) >= self.max_per_target:
            # Prune the weakest hypothesis by support and preference for simpler rules.
            bucket.sort(key=lambda x: (len(x.supporting_evidence), -E.size(x.rule)))
            victim = bucket.pop(0)
            victim.status = "PRUNED_BOUND"
            self.eliminated.append(victim)
            self.pruned_count += 1
        bucket.append(h)
        return True

    def add_many(self, hs: Iterable[Hypothesis]):
        for h in hs:
            self.add(h)

    def targets(self):
        return sorted(self.hypotheses)

    def active(self, target: str) -> List[Hypothesis]:
        return [h for h in self.hypotheses.get(target, []) if h.status != "CONTRADICTED"]

    def observe(self, target: str, env: Dict[str, Any], observed: Any, evidence_id: str):
        for h in self.hypotheses.get(target, []):
            if h.status == "CONTRADICTED":
                continue
            try:
                pred = h.predict(env)
            except Exception:
                h.record_contradiction(evidence_id)
                continue
            if pred == observed:
                h.record_support(evidence_id)
            else:
                h.record_contradiction(evidence_id)
                if h in self.hypotheses[target]:
                    self.hypotheses[target].remove(h)
                    self.eliminated.append(h)

    def predict(self, target: str, env: Dict[str, Any]) -> Dict[str, Any]:
        active = self.active(target)
        if not active:
            return {"status": "UNKNOWN", "agree": False, "outcomes": [], "hypotheses": []}
        outcomes = []
        by_value = {}
        for h in active:
            try:
                val = h.predict(env)
            except Exception:
                val = ("__error__", h.id)
            key = (type(val).__name__, val)
            by_value.setdefault(key, []).append(h.id)
            if val not in outcomes:
                outcomes.append(val)
        agree = len(outcomes) == 1
        return {
            "status": "SUPPORTED_WITHIN_SCOPE" if agree else "UNKNOWN",
            "agree": agree,
            "outcomes": outcomes,
            "hypotheses": [h.id for h in active],
            "by_value": {str(k): v for k, v in by_value.items()},
        }

    def disagreeing_pairs(self, target: str, env: Dict[str, Any]) -> int:
        active = self.active(target)
        vals = set()
        for h in active:
            try:
                vals.add((type(h.predict(env)).__name__, h.predict(env)))
            except Exception:
                vals.add(("error", h.id))
        return max(0, len(vals) - 1)

    def summary(self) -> Dict[str, Any]:
        return {
            "targets": {t: len(self.hypotheses.get(t, [])) for t in sorted(self.hypotheses)},
            "active_total": sum(len(self.active(t)) for t in self.hypotheses),
            "eliminated": len(self.eliminated),
            "pruned_bound": self.pruned_count,
            "bounded": self.max_per_target,
        }


# ---------------------------------------------------------------- activation family
def activation_hypotheses(observations: List[Dict[str, Any]], n_actions: int = 1) -> List[Hypothesis]:
    """Generate compact candidate mechanisms for the synthetic activation world.

    Observations are dicts with keys active, resource, timer, mode, dep before and
    after, plus action. This demonstrates the manager on an ambiguous family; it is
    not used by the frozen-suite constructor.
    """
    action_names = sorted({o["action"] for o in observations})
    # Candidate mechanism templates per observed action.
    templates = []
    for name in action_names:
        templates.extend(
            [
                ("always", E.const(1)),
                ("toggle", E.If(E.Var("active"), E.const(0), E.const(1))),
                ("needs_resource", E.const(1)),
                ("needs_dependency", E.const(1)),
                ("delayed", E.Var("active")),
                ("threshold", E.const(1)),
                ("conditional", E.If(E.Var("dep"), E.const(1), E.const(0))),
                ("reset_zero", E.const(0)),
            ]
        )
    hs = []
    for name, (kind, rule) in templates:
        h = Hypothesis(target=f"effect:{name}:active", rule=rule, applicable_conditions={"mechanism": kind, "action": name})
        hs.append(h)
    return hs
