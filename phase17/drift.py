"""Component K: drift detection, classified contradiction and targeted correction."""

from __future__ import annotations

import copy
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import expr as E
from .evidence import EvidenceRecord, EvidenceStore
from .learner import synthesize_expression
from .model import ActionRule, LearnedWorldModel
from .uncertainty import Prediction, QualifiedSimulator


@dataclass
class DriftEvent:
    kind: str
    step: int
    action: Optional[str]
    predicted: Optional[Dict[str, Any]]
    observed: Dict[str, Any]
    affected_rules: List[str] = field(default_factory=list)
    earliest_divergence: int = 0
    reason: str = ""
    detection_latency: int = 0

    def to_dict(self):
        return {
            "kind": self.kind,
            "step": self.step,
            "action": self.action,
            "predicted": self.predicted,
            "observed": self.observed,
            "affected_rules": list(self.affected_rules),
            "earliest_divergence": self.earliest_divergence,
            "reason": self.reason,
            "detection_latency": self.detection_latency,
        }


def _same_state(a, b):
    return tuple(a) == tuple(b)


def classify_drift(
    model: LearnedWorldModel,
    state: Tuple[Any, ...],
    action: str,
    predicted: Prediction,
    actual: Any,
    step: int = 0,
    expected_state: Optional[Tuple[Any, ...]] = None,
    available_labels: Optional[Sequence[str]] = None,
) -> Optional[DriftEvent]:
    if available_labels is not None and action not in available_labels:
        return DriftEvent("structural_drift", step, action, None, {"error": "action missing"}, reason="available action set changed")
    if action not in model.actions:
        return DriftEvent("structural_drift", step, action, None, {"accepted": actual.accepted}, reason="unknown action schema")
    if expected_state is not None and not _same_state(state, expected_state):
        return DriftEvent(
            "state_drift", step, action, {"expected_state": list(expected_state)}, {"state": list(state)},
            affected_rules=[action], earliest_divergence=step, reason="observed state differs from prior predicted state",
        )
    tags = []
    if predicted is None or predicted.state is None:
        tags.append("unpredicted")
    else:
        if predicted.accepted != actual.accepted:
            tags.append("acceptance")
        if predicted.accepted and actual.accepted:
            if tuple(predicted.state) != tuple(actual.state):
                tags.append("state")
            if predicted.reward != actual.reward:
                tags.append("reward")
            if bool(predicted.terminated) != bool(actual.terminated):
                tags.append("terminated")
        elif not predicted.accepted and not actual.accepted:
            pass
    if not tags:
        return None
    kind = "behavioral_drift"
    reason = "observation contradicts rule"
    if tags == ["acceptance"]:
        reason = "acceptance/precondition rule contradicted"
    elif "state" in tags and predicted is not None and predicted.state is not None and predicted.accepted and actual.accepted:
        # Detect semantic polarity inversion on a changed variable.
        pstate, astate = list(predicted.state), list(actual.state)
        changed = [i for i in range(min(len(pstate), len(astate))) if pstate[i] != astate[i]]
        for i in changed:
            before = state[i] if i < len(state) else None
            pdelta = pstate[i] - before if isinstance(pstate[i], (int, float)) and not isinstance(pstate[i], bool) and isinstance(before, (int, float)) and not isinstance(before, bool) else None
            adelta = astate[i] - before if isinstance(astate[i], (int, float)) and not isinstance(astate[i], bool) and isinstance(before, (int, float)) and not isinstance(before, bool) else None
            if isinstance(before, bool):
                if (pstate[i] == before) != (astate[i] == before):
                    kind = "semantic_drift"
                    reason = "action effect inversion on boolean actuator"
            elif pdelta is not None and adelta is not None and pdelta != 0 and adelta == -pdelta:
                kind = "semantic_drift"
                reason = "action effect polarity inversion"
    rule = model.actions.get(action)
    affected = [rule.id] if rule else []
    # Also invalidate derived rules depending on changed state variables.
    for d, expr in model.derived_rules.items():
        if set(E.variables(expr)) & set(model.var_names):
            # Conservatively mark affected derived variables when their inputs touched by action
            if rule and set(E.variables(expr)) & {n for n in model.var_names if n in E.variables(rule.effects.get(n, E.const(0)))}:
                pass
    return DriftEvent(
        kind,
        step,
        action,
        {"accepted": predicted.accepted, "state": list(predicted.state) if predicted.state is not None else None, "reward": predicted.reward},
        {"accepted": actual.accepted, "state": list(actual.state), "reward": actual.reward},
        affected_rules=affected,
        earliest_divergence=step,
        reason=reason,
        detection_latency=1,
    )


def repair_actions(model: LearnedWorldModel, evidence: Sequence[EvidenceRecord], affected_labels: Sequence[str], reason: str = "counterexample") -> Tuple[LearnedWorldModel, Dict[str, Any]]:
    """Re-synthesize only the affected action rules, preserving unaffected knowledge."""
    new = copy.deepcopy(model)
    var_names = new.var_names
    var_types = new.var_types
    state_vars = [v for v in var_names if v not in new.derived_rules]
    report = {"repaired": [], "unresolved": [], "preserved_rules": 0, "reason": reason}

    def env_of(state):
        return {var_names[i]: state[i] for i in range(len(var_names))}

    changed = False
    for label in affected_labels:
        recs = [r for r in evidence if r.action == label]
        if not recs:
            report["unresolved"].append(f"{label}:no_evidence")
            continue
        pre_examples = [(env_of(tuple(r.before)), bool(r.accepted)) for r in recs]
        pre_fit = synthesize_expression(var_names, var_types, pre_examples, "bool", max_depth=4, max_candidates=2)
        if not pre_fit.fitted:
            report["unresolved"].append(f"{label}:precondition")
            continue
        old = new.actions[label]
        accepted = [r for r in recs if r.accepted]
        effects = {}
        alts = {}
        if pre_fit.alternatives:
            alts["__precondition__"] = pre_fit.alternatives
        unresolved_effect = False
        for sv in state_vars:
            idx = var_names.index(sv)
            if not accepted:
                continue
            changed_var = any(tuple(r.after)[idx] != tuple(r.before)[idx] for r in accepted)
            if not changed_var:
                continue
            ex = [(env_of(tuple(r.before)), tuple(r.after)[idx]) for r in accepted]
            fit = synthesize_expression(var_names, var_types, ex, var_types[sv], max_depth=4, max_candidates=2)
            if not fit.fitted:
                report["unresolved"].append(f"{label}:{sv}")
                unresolved_effect = True
                break
            effects[sv] = fit.expr
            if fit.alternatives:
                alts[sv] = fit.alternatives
        if unresolved_effect:
            continue
        new_version = f"{old.version}+repair{len(old.evidence_ids) % 97}"
        rule = ActionRule(
            label=label,
            precondition=pre_fit.expr,
            effects=effects,
            evidence_ids=tuple(r.id for r in recs),
            version=new_version,
            status="SUPPORTED_WITHIN_SCOPE",
            assumptions=old.assumptions,
            applicability=old.applicability,
            validation_scope={"evidence_records": len(recs), "accepted": len(accepted), "repaired_from": old.version},
            alternatives=alts,
        )
        new.actions[label] = rule
        report["repaired"].append({"label": label, "old_version": old.version, "new_version": new_version, "old_rule": old.id, "new_rule": rule.id})
        changed = True
    report["preserved_rules"] = len(new.actions) - len(affected_labels)
    if changed:
        # Bump model version; only affected rules changed.
        try:
            major = int(str(new.version).replace("v", "").split(".")[0])
        except Exception:
            major = 1
        new.version = f"v{major + 1}"
        new.compile_python()
    new.metadata["last_repair"] = report
    return new, report


class DriftMonitor:
    """Predict -> execute -> compare -> invalidate -> repair -> revalidate loop."""

    def __init__(self, model: LearnedWorldModel, store: EvidenceStore):
        # The monitor owns a private copy so environmental drift in one deployment
        # cannot silently mutate a reusable validated model or cache entry.
        self.model = copy.deepcopy(model)
        self.store = store
        self.sim = QualifiedSimulator(self.model, store)
        self.events: List[DriftEvent] = []
        self.versions: List[Dict[str, Any]] = [{"version": self.model.version, "model": copy.deepcopy(self.model)}]
        self.expected_state: Optional[Tuple[Any, ...]] = None
        self.detection_sequence: Dict[str, int] = {}

    def observe(self, state: Sequence[Any], label: str, actual, step: int = 0, available_labels: Optional[Sequence[str]] = None) -> Optional[DriftEvent]:
        state = tuple(state)
        # Drift detection compares observed reality against the primary executable
        # rule; epistemic uncertainty from competing hypotheses is tracked separately
        # and must not be mislabeled as environmental drift.
        if label in self.model.actions:
            raw = self.model.step(state, label)
            pred = Prediction(
                tuple(raw.state), raw.accepted, "SUPPORTED_WITHIN_SCOPE",
                reward=raw.reward, terminated=raw.terminated, invariants=raw.invariants,
                model_safe=True, accepted_by_simulator=True,
            )
        else:
            pred = self.sim.predict(state, label)
        event = classify_drift(
            self.model,
            state,
            label,
            pred,
            actual,
            step=step,
            expected_state=self.expected_state,
            available_labels=available_labels,
        )
        # Always append the new real observation to immutable evidence.
        rec = self.store.add(
            action=label,
            before=state,
            after=actual.state,
            accepted=actual.accepted,
            reward=actual.reward,
            terminated=actual.terminated,
            invariants=actual.invariants,
            source="drift_monitor",
            rule_versions=(self.model.actions[label].version,) if label in self.model.actions else (),
            dependencies=(self.model.actions[label].id,) if label in self.model.actions else (),
        )
        if event is not None:
            self.events.append(event)
            if event.action is not None and event.action not in self.detection_sequence:
                self.detection_sequence[event.action] = rec.sequence
            for rid in event.affected_rules:
                self.store.invalidate_rule(rid, event.reason)
            if event.action in self.model.actions:
                self.model.actions[event.action].status = "STALE"
        if actual.accepted:
            self.expected_state = tuple(actual.state)
        return event

    def repair(self, affected_labels: Sequence[str], reason: str = "drift") -> Dict[str, Any]:
        # Old evidence for a changed rule belongs to the previous environment version;
        # repair uses observations from the first detected contradiction onward.
        affected = set(affected_labels)
        filtered = []
        for r in self.store.records:
            if r.action in affected:
                start = self.detection_sequence.get(r.action, 0)
                if r.sequence >= start:
                    filtered.append(r)
            else:
                filtered.append(r)
        repaired, report = repair_actions(self.model, filtered, affected_labels, reason=reason)
        if report["repaired"]:
            self.model = repaired
            self.sim = QualifiedSimulator(self.model, self.store)
            self.versions.append({"version": self.model.version, "model": copy.deepcopy(self.model)})
        return report

    def rollback_model(self, version: str) -> bool:
        for entry in reversed(self.versions):
            if entry["version"] == version:
                self.model = copy.deepcopy(entry["model"])
                self.sim = QualifiedSimulator(self.model, self.store)
                return True
        return False


def rollback_simulation(checkpoints: List[Dict[str, Any]], step: int) -> Optional[Tuple[Any, ...]]:
    valid = [c for c in checkpoints if c.get("step", -1) <= step]
    if not valid:
        return None
    return tuple(valid[-1]["state"])
