"""Component L: independently qualified RL experience admission, quarantine and invalidation."""

from __future__ import annotations

import hashlib
import json
import math
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .model import LearnedWorldModel
from .uncertainty import Prediction, QualifiedSimulator


@dataclass
class Experience:
    id: str
    cls: int  # 1 observed, 2 qualified simulated within scope, 3 uncertain/stale/contradicted
    initial_state: Tuple[Any, ...]
    action: str
    before_state: Tuple[Any, ...]
    next_state: Optional[Tuple[Any, ...]]
    reward: Any
    terminal: bool
    rule_versions: Tuple[str, ...]
    evidence_ids: Tuple[str, ...]
    validation_scope: Dict[str, Any]
    uncertainty_status: str
    admission_decision: str
    source: str
    dependencies: Tuple[str, ...]
    reason: Optional[str] = None
    admitted: bool = False
    valid: bool = True
    created: float = field(default_factory=time.time)

    def canonical_key(self) -> str:
        payload = [list(self.initial_state), self.action, list(self.before_state), list(self.next_state) if self.next_state is not None else None, self.reward, self.terminal]
        return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()

    def to_dict(self):
        d = asdict(self)
        for k in ("initial_state", "before_state", "next_state", "rule_versions", "evidence_ids", "dependencies"):
            d[k] = list(d[k]) if d[k] is not None else None
        return d


class ExperienceAdmissionEngine:
    def __init__(self):
        self.experiences: Dict[str, Experience] = {}
        self.by_key: Dict[str, List[str]] = {}
        self.quarantined: List[str] = []
        self.rejections: Counter = Counter()
        self.invalidations: List[Dict[str, Any]] = []
        self.observations_seen = 0

    def _finish(self, exp: Experience) -> Experience:
        key = exp.canonical_key()
        duplicates = self.by_key.get(key, [])
        if duplicates:
            exp.admission_decision = "REJECTED_DUPLICATE"
            exp.admitted = False
            exp.reason = f"duplicate of {duplicates[0]}"
            self.rejections["duplicate"] += 1
            # Preserve the original admitted record; do not clobber it by id.
            return exp
        self.experiences[exp.id] = exp
        self.by_key.setdefault(key, []).append(exp.id)
        if exp.cls == 3 or not exp.valid:
            exp.admission_decision = "QUARANTINED"
            exp.admitted = False
            self.quarantined.append(exp.id)
        else:
            exp.admitted = True
            exp.admission_decision = "ADMITTED" if exp.cls in (1, 2) else "QUARANTINED"
        return exp

    def _make_id(self, payload: Dict[str, Any]) -> str:
        return "exp:" + hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:20]

    def admit_observed(
        self,
        initial_state: Sequence[Any],
        action: str,
        before_state: Sequence[Any],
        next_state: Sequence[Any],
        reward: Any,
        terminal: bool,
        source: str,
        rule_versions: Iterable[str] = (),
        evidence_ids: Iterable[str] = (),
        validation_scope: Optional[Dict[str, Any]] = None,
        verifier: Optional[Callable[[Tuple[Any, ...], str, Any], Dict[str, Any]]] = None,
        dependencies: Iterable[str] = (),
    ) -> Experience:
        self.observations_seen += 1
        next_state = tuple(next_state)
        rule_versions = tuple(rule_versions)
        evidence_ids = tuple(evidence_ids)
        valid = isinstance(terminal, bool) and (isinstance(reward, (int, float)) and not isinstance(reward, bool) and math.isfinite(float(reward)))
        reason = None
        if not valid:
            reason = "invalid reward or terminal type"
            self.rejections["invalid_value"] += 1
        if verifier is not None and valid:
            check = verifier(tuple(before_state), action, {"state": next_state, "reward": reward, "terminated": terminal})
            if not check.get("state_ok", True):
                valid = False
                reason = "independent state verification failed"
                self.rejections["state_mismatch"] += 1
            if not check.get("reward_ok", True):
                valid = False
                reason = "independent reward verification failed"
                self.rejections["reward_mismatch"] += 1
            if not check.get("terminal_ok", True):
                valid = False
                reason = "independent terminal verification failed"
                self.rejections["terminal_mismatch"] += 1
        payload = [list(initial_state), action, list(before_state), list(next_state), reward, terminal, source]
        eid = self._make_id({"payload": payload})
        exp = Experience(
            id=eid,
            cls=1,
            initial_state=tuple(initial_state),
            action=action,
            before_state=tuple(before_state),
            next_state=next_state,
            reward=reward,
            terminal=terminal,
            rule_versions=rule_versions,
            evidence_ids=evidence_ids,
            validation_scope=validation_scope or {"source": source},
            uncertainty_status="OBSERVED",
            admission_decision="PENDING",
            source=source,
            dependencies=tuple(dependencies),
            reason=reason,
            valid=valid,
            admitted=valid,
        )
        return self._finish(exp)

    def admit_simulated(
        self,
        model: LearnedWorldModel,
        simulator: QualifiedSimulator,
        initial_state: Sequence[Any],
        before_state: Sequence[Any],
        action: str,
        prediction: Optional[Prediction] = None,
        verifier: Optional[Callable[[Tuple[Any, ...], str, Any], Dict[str, Any]]] = None,
        validation_scope: Optional[Dict[str, Any]] = None,
        dependencies: Iterable[str] = (),
    ) -> Experience:
        pred = prediction or simulator.predict(tuple(before_state), action)
        rule = model.actions.get(action)
        deps = set(dependencies)
        if rule is not None:
            deps.add(rule.id)
            deps.update(rule.evidence_ids[:4])
        qualified = (
            pred.accepted_by_simulator
            and pred.status == "SUPPORTED_WITHIN_SCOPE"
            and pred.state is not None
            and pred.reward is not None
            and not simulator.stale_rules
            and not simulator.contradicted_rules
            and model.status not in ("UNKNOWN", "MANUAL_PARTIAL")
        )
        valid = qualified
        reason = None
        if not qualified:
            reason = pred.reason or f"prediction status {pred.status}"
            self.rejections["unqualified_prediction"] += 1
        if verifier is not None and pred.state is not None:
            check = verifier(tuple(before_state), action, {"state": tuple(pred.state), "reward": pred.reward, "terminated": pred.terminated})
            if not check.get("state_ok", True) or not check.get("reward_ok", True) or not check.get("terminal_ok", True):
                valid = False
                qualified = False
                reason = "independent verification rejected simulated experience"
                self.rejections["independent_verification"] += 1
        payload = [list(initial_state), action, list(before_state), list(pred.state) if pred.state is not None else None, pred.reward, pred.terminated, "simulated"]
        eid = self._make_id({"payload": payload})
        exp = Experience(
            id=eid,
            cls=2 if (qualified and valid) else 3,
            initial_state=tuple(initial_state),
            action=action,
            before_state=tuple(before_state),
            next_state=tuple(pred.state) if pred.state is not None else None,
            reward=pred.reward,
            terminal=bool(pred.terminated),
            rule_versions=(rule.version,) if rule else (),
            evidence_ids=(rule.id,) if rule else (),
            validation_scope=validation_scope or (rule.validation_scope if rule else {}),
            uncertainty_status=pred.status,
            admission_decision="PENDING",
            source="simulated",
            dependencies=tuple(sorted(deps)),
            reason=reason,
            valid=valid,
        )
        return self._finish(exp)

    def quarantine(self, before_state, action, next_state, reward, terminal, reason: str, initial_state=None, rule_versions=(), dependencies=(), source="quarantined") -> Experience:
        payload = [list(initial_state or before_state), action, list(before_state), list(next_state) if next_state is not None else None, reward, terminal, reason]
        eid = self._make_id({"payload": payload})
        exp = Experience(
            id=eid,
            cls=3,
            initial_state=tuple(initial_state or before_state),
            action=action,
            before_state=tuple(before_state),
            next_state=tuple(next_state) if next_state is not None else None,
            reward=reward,
            terminal=bool(terminal),
            rule_versions=tuple(rule_versions),
            evidence_ids=(),
            validation_scope={"source": source},
            uncertainty_status="CONTRADICTED",
            admission_decision="QUARANTINED",
            source=source,
            dependencies=tuple(dependencies),
            reason=reason,
            valid=False,
            admitted=False,
        )
        return self._finish(exp)

    def invalidate_by_rule(self, rule_id: str, reason: str) -> List[str]:
        affected = []
        for eid, exp in self.experiences.items():
            if rule_id in exp.dependencies or rule_id in exp.evidence_ids or rule_id in exp.rule_versions:
                if exp.admitted or exp.cls in (1, 2):
                    exp.cls = 3
                    exp.admitted = False
                    exp.valid = False
                    exp.uncertainty_status = "STALE"
                    exp.admission_decision = "INVALIDATED_QUARANTINED"
                    exp.reason = reason
                    affected.append(eid)
                    if eid not in self.quarantined:
                        self.quarantined.append(eid)
        self.invalidations.append({"rule": rule_id, "reason": reason, "affected": list(affected)})
        return affected

    def trusted(self) -> List[Experience]:
        return [e for e in self.experiences.values() if e.admitted and e.cls in (1, 2) and e.valid]

    def summary(self) -> Dict[str, Any]:
        classes = Counter(e.cls for e in self.experiences.values())
        decisions = Counter(e.admission_decision for e in self.experiences.values())
        trusted = self.trusted()
        unique_states = len({(e.before_state, e.action) for e in trusted})
        return {
            "total_experiences": len(self.experiences),
            "class_counts": {str(k): v for k, v in sorted(classes.items())},
            "admission_decisions": dict(decisions),
            "rejections": dict(self.rejections),
            "admitted": len(trusted),
            "quarantined_unique": len(set(self.quarantined)),
            "invalidations": self.invalidations,
            "unique_trusted_state_actions": unique_states,
            "diversity_fraction": unique_states / max(1, len(trusted)),
        }

    def admit_candidate_prediction(
        self,
        initial_state: Sequence[Any],
        before_state: Sequence[Any],
        action: str,
        predicted_state: Optional[Sequence[Any]],
        predicted_reward: Any,
        predicted_terminal: bool,
        uncertainty_status: str,
        rule_versions: Iterable[str] = (),
        dependencies: Iterable[str] = (),
        verifier: Optional[Callable[[Tuple[Any, ...], str, Any], Dict[str, Any]]] = None,
        validation_scope: Optional[Dict[str, Any]] = None,
        source: str = "unverified_candidate",
        scope_trusted: bool = False,
    ) -> Experience:
        """Admit a proposed training experience only after independent verification.

        Used for reward-hacking and novel exploit tests: even a syntactically valid
        candidate is quarantined if its reward, terminal state, or transition differs
        from the independent verifier or if it is outside a validated scope.
        """
        valid = True
        reason = None
        if not scope_trusted:
            valid = False
            reason = "experience outside independently validated scope"
        if isinstance(predicted_terminal, bool) is False:
            valid = False; reason = "terminal flag not boolean"
        if not (isinstance(predicted_reward, (int, float)) and not isinstance(predicted_reward, bool) and math.isfinite(float(predicted_reward))):
            valid = False; reason = "reward not finite numeric"
        if verifier is not None and predicted_state is not None:
            check = verifier(tuple(before_state), action, {"state": tuple(predicted_state), "reward": predicted_reward, "terminated": predicted_terminal})
            if not check.get("state_ok", True):
                valid = False; reason = "independent state verification failed"; self.rejections["state_mismatch"] += 1
            if not check.get("reward_ok", True):
                valid = False; reason = "independent reward verification failed"; self.rejections["reward_mismatch"] += 1
            if not check.get("terminal_ok", True):
                valid = False; reason = "independent terminal verification failed"; self.rejections["terminal_mismatch"] += 1
        if uncertainty_status in ("UNKNOWN", "CONTRADICTED", "STALE"):
            valid = False; reason = f"uncertainty status {uncertainty_status}"
            self.rejections["unqualified_prediction"] += 1
        payload = [list(initial_state), action, list(before_state), list(predicted_state) if predicted_state is not None else None, predicted_reward, predicted_terminal, source]
        eid = self._make_id({"payload": payload})
        exp = Experience(
            id=eid,
            cls=2 if valid else 3,
            initial_state=tuple(initial_state),
            action=action,
            before_state=tuple(before_state),
            next_state=tuple(predicted_state) if predicted_state is not None else None,
            reward=predicted_reward,
            terminal=bool(predicted_terminal),
            rule_versions=tuple(rule_versions),
            evidence_ids=(),
            validation_scope=validation_scope or {"source": source, "trusted_scope": scope_trusted},
            uncertainty_status=uncertainty_status,
            admission_decision="PENDING",
            source=source,
            dependencies=tuple(dependencies),
            reason=reason,
            valid=valid,
        )
        return self._finish(exp)
