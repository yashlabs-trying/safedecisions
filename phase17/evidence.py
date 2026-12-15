"""Component G: persistent immutable evidence, provenance and invalidation indices."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple


@dataclass(frozen=True)
class EvidenceRecord:
    id: str
    environment: str
    version: str
    initial_state: Tuple[Any, ...]
    action: Optional[str]
    before: Tuple[Any, ...]
    after: Tuple[Any, ...]
    accepted: bool
    reward: Any
    terminated: bool
    invariants: Tuple[bool, ...]
    sequence: int
    source: str
    rule_versions: Tuple[str, ...] = ()
    dependencies: Tuple[str, ...] = ()
    timestamp: float = 0.0
    scope: str = "observed"

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        for k in ("initial_state", "before", "after", "invariants", "rule_versions", "dependencies"):
            d[k] = list(d[k])
        return d


class EvidenceStore:
    """Append-only evidence store with incremental indices and compact summaries."""

    def __init__(self, environment: str, version: str = "v1"):
        self.environment = environment
        self.version = version
        self.records: List[EvidenceRecord] = []
        self._by_id: Dict[str, EvidenceRecord] = {}
        self._by_action: Dict[str, List[str]] = {}
        self._by_state: Dict[Tuple[Any, ...], List[str]] = {}
        self._by_rule: Dict[str, List[str]] = {}
        self._next_seq = 0
        self._initial: Tuple[Any, ...] = ()
        self.invalidated_rules: Dict[str, str] = {}

    def set_initial(self, state: Iterable[Any]):
        self._initial = tuple(state)

    def add(
        self,
        action: Optional[str],
        before: Iterable[Any],
        after: Iterable[Any],
        accepted: bool,
        reward: Any = None,
        terminated: bool = False,
        invariants: Iterable[bool] = (),
        source: str = "interaction",
        rule_versions: Iterable[str] = (),
        dependencies: Iterable[str] = (),
        scope: str = "observed",
    ) -> EvidenceRecord:
        seq = self._next_seq
        self._next_seq += 1
        payload = {
            "environment": self.environment,
            "version": self.version,
            "initial": list(self._initial),
            "action": action,
            "before": list(before),
            "after": list(after),
            "accepted": bool(accepted),
            "reward": reward,
            "terminated": bool(terminated),
            "sequence": seq,
            "source": source,
        }
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:24]
        rec = EvidenceRecord(
            id=f"ev:{digest}",
            environment=self.environment,
            version=self.version,
            initial_state=self._initial,
            action=action,
            before=tuple(before),
            after=tuple(after),
            accepted=bool(accepted),
            reward=reward,
            terminated=bool(terminated),
            invariants=tuple(bool(x) for x in invariants),
            sequence=seq,
            source=source,
            rule_versions=tuple(rule_versions),
            dependencies=tuple(dependencies),
            timestamp=time.time(),
            scope=scope,
        )
        if rec.id in self._by_id:
            return self._by_id[rec.id]
        self.records.append(rec)
        self._by_id[rec.id] = rec
        if action is not None:
            self._by_action.setdefault(action, []).append(rec.id)
        self._by_state.setdefault(rec.before, []).append(rec.id)
        for r in rule_versions:
            self._by_rule.setdefault(r, []).append(rec.id)
        return rec

    def get(self, rid: str) -> EvidenceRecord:
        return self._by_id[rid]

    def query(self, action: Optional[str] = None, before: Optional[Tuple[Any, ...]] = None) -> List[EvidenceRecord]:
        if action is not None and before is not None:
            ids = set(self._by_action.get(action, ())) & set(self._by_state.get(tuple(before), ()))
        elif action is not None:
            ids = set(self._by_action.get(action, ()))
        elif before is not None:
            ids = set(self._by_state.get(tuple(before), ()))
        else:
            ids = set(self._by_id)
        return [self._by_id[i] for i in sorted(ids, key=lambda x: self._by_id[x].sequence)]

    def summary(self) -> Dict[str, Any]:
        actions = {a: len(v) for a, v in sorted(self._by_action.items())}
        return {
            "environment": self.environment,
            "version": self.version,
            "records": len(self.records),
            "unique_before_states": len(self._by_state),
            "actions": actions,
            "invalidated_rules": dict(self.invalidated_rules),
        }

    def invalidate_rule(self, rule_id: str, reason: str) -> List[str]:
        self.invalidated_rules[rule_id] = reason
        return list(self._by_rule.get(rule_id, ()))

    def referenced_by(self, rule_id: str) -> List[EvidenceRecord]:
        return [self._by_id[i] for i in self._by_rule.get(rule_id, ())]

    def export(self) -> List[Dict[str, Any]]:
        return [r.to_dict() for r in self.records]

    def compact_signatures(self) -> List[Tuple[Optional[str], Tuple[Any, ...], Tuple[Any, ...], bool]]:
        return [(r.action, r.before, r.after, r.accepted) for r in self.records]
