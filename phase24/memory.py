"""Functional persistent mathematical mechanism memory for Phase 24.

MEMORY A stores reusable established mechanisms; MEMORY B stores experimental
hypotheses; runtime state remains in the engine and is never persisted as shared
knowledge. Every stored pattern has evidence, assumptions/schema, counterexamples,
applications and status. The store is a JSON file persisted across process starts.
"""
from __future__ import annotations
import json, os, tempfile, time, uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

SCHEMA_VERSION = 1


def _schema_key(schema: Dict[str, Any]) -> str:
    return json.dumps(schema, sort_keys=True)


class PersistentMechanismMemory:
    def __init__(self, path: str, run_id: Optional[str] = None, write_through: bool = True):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id or f"run-{uuid.uuid4().hex[:8]}"
        self.write_through = write_through
        self.events: List[Dict[str, Any]] = []
        self.state = {"schema_version": SCHEMA_VERSION, "memory_A": {}, "memory_B": {},
                      "events": [], "stats": {"writes": 0, "retrievals": 0, "challenges": 0,
                                              "adaptations": 0, "accepted": 0, "rejected": 0,
                                              "promotions": 0, "revocations": 0}}
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text())
                if loaded.get("schema_version") == SCHEMA_VERSION:
                    self.state = loaded
                    self.state.setdefault("events", [])
                    for k, v in self.state["stats"].items():
                        self.state["stats"][k] = int(self.state["stats"].get(k, 0))
            except Exception:
                pass

    # ---------- persistence ----------
    def _event(self, event: str, **kw):
        rec = {"ts": round(time.time(), 6), "run_id": self.run_id, "event": event, **kw}
        self.events.append(rec)
        self.state["events"].append(rec)
        if len(self.state["events"]) > 8000:
            self.state["events"] = self.state["events"][-8000:]
        self.persist()

    def persist(self):
        if not self.write_through:
            return
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.state, indent=1, default=str))
        os.replace(tmp, self.path)

    def snapshot(self, label: str = "") -> Dict[str, Any]:
        return {"snapshot": label, "path": str(self.path), "stats": dict(self.state["stats"]),
                "memory_A": len(self.state["memory_A"]), "memory_B": len(self.state["memory_B"]),
                "events_tail": self.state["events"][-20:]}

    # ---------- write ----------
    @staticmethod
    def schema_of(obs_types: Dict[str, str], labels: Sequence[str]) -> Dict[str, Any]:
        return {"n_obs": len(obs_types), "n_actions": len(labels),
                "obs_types": [obs_types[k] for k in sorted(obs_types)]}

    def write_pattern(self, family: str, params: Dict[str, Any], schema: Dict[str, Any],
                      env_id: str, var_types: Optional[Dict[str, str]] = None,
                      complexity: int = 3, initial: Optional[Sequence[Any]] = None,
                      source: str = "learned") -> Dict[str, Any]:
        key_schema = _schema_key(schema)
        # numeric portion of parameters is transferable across random action labels
        numeric = {k: v for k, v in params.items() if isinstance(v, (int, float, bool)) and k not in ("initial_override",)}
        for pid, p in self.state["memory_B"].items():
            for parent in self.state["memory_A"].values():
                if parent.get("schema_key") == key_schema and parent.get("family") == family and parent.get("numeric_params") == numeric:
                    # one canonical record: memory B points to/duplicates promotion metadata
                    pass
        # find existing identical pattern across A/B
        existing = None
        for bucket in ("memory_A", "memory_B"):
            for pid, p in self.state[bucket].items():
                if p.get("schema_key") == key_schema and p.get("family") == family and p.get("numeric_params") == numeric:
                    existing = p; break
            if existing: break
        if existing is not None:
            existing.setdefault("environments", [])
            if env_id not in existing["environments"]:
                existing["environments"].append(env_id)
            existing.setdefault("applications", 0)
            self.state["stats"]["writes"] += 1  # evidence write counted
            self._event("write_existing_pattern", pattern_id=existing["id"], family=family,
                        env_id=env_id, schema=schema, numeric_params=numeric)
            return existing
        pid = "pat-" + uuid.uuid4().hex[:10]
        pattern = {
            "id": pid, "family": family, "numeric_params": numeric, "params": dict(params),
            "schema": schema, "schema_key": key_schema, "var_types": dict(var_types or {}),
            "initial": list(initial or []), "complexity": int(complexity), "source": source,
            "assumptions": ["deterministic observed conduct", "actions drawn from same interface"],
            "preconditions": ["schema compatibility", "fresh-sequence validation"],
            "counterexamples": [], "environments": [env_id], "applications": 0,
            "challenges": 0, "accepted": 0, "rejected": 0, "adaptations": [],
            "created_run": self.run_id, "status": "EXPERIMENTAL",
        }
        self.state["memory_B"][pid] = pattern
        self.state["stats"]["writes"] += 1
        self._event("write", pattern_id=pid, family=family, env_id=env_id, schema=schema,
                    numeric_params=numeric, memory="B")
        return pattern

    # ---------- retrieval/challenge/outcome ----------
    def retrieve(self, schema: Dict[str, Any], limit: int = 24) -> List[Dict[str, Any]]:
        key = _schema_key(schema)
        found = []
        for bucket in ("memory_A", "memory_B"):
            for pid, p in self.state[bucket].items():
                if p.get("schema_key") != key: continue
                if p.get("status") == "REVOKED": continue
                accepted = int(p.get("accepted", 0)); rejected = int(p.get("rejected", 0))
                # Memory A established first; then successful experimental patterns; penalize failures
                score = (100 if bucket == "memory_A" else 40) + 8 * accepted - 10 * rejected - p.get("complexity", 0) * 0.1
                found.append((score, pid, bucket, p))
        found.sort(key=lambda x: (-x[0], x[1]))
        out = []
        for score, pid, bucket, p in found[:limit]:
            p["applications"] = int(p.get("applications", 0)) + 1
            out.append({"id": pid, "bucket": bucket, "score": round(score, 3),
                        "family": p["family"], "numeric_params": p["numeric_params"],
                        "initial": p.get("initial", []), "complexity": p.get("complexity", 3)})
            self.state["stats"]["retrievals"] += 1
            self._event("retrieve", pattern_id=pid, bucket=bucket, family=p["family"],
                        env_id=None, schema=schema, score=round(score, 3))
        return out

    def challenge(self, pattern_id: str, env_id: str) -> bool:
        p = self._find(pattern_id)
        if p is None or p.get("status") == "REVOKED":
            return False
        p["challenges"] = int(p.get("challenges", 0)) + 1
        self.state["stats"]["challenges"] += 1
        self._event("challenge", pattern_id=pattern_id, family=p["family"], env_id=env_id,
                    challenges=p["challenges"], status=p.get("status"))
        return True

    def record_accept(self, pattern_id: str, env_id: str, adapted_params: Optional[Dict[str, Any]] = None,
                      reason: str = "independent_validation") -> Optional[Dict[str, Any]]:
        p = self._find(pattern_id)
        if p is None or p.get("status") == "REVOKED":
            return None
        p["accepted"] = int(p.get("accepted", 0)) + 1
        self.state["stats"]["accepted"] += 1
        if env_id not in p.setdefault("environments", []):
            p["environments"].append(env_id)
        adapted = False
        if adapted_params:
            numeric = {k: v for k, v in adapted_params.items() if isinstance(v, (int, float, bool)) and k not in ("initial_override",)}
            if numeric and numeric != p.get("numeric_params"):
                p["adaptations"].append({"env_id": env_id, "from": p.get("numeric_params"),
                                         "to": numeric, "run_id": self.run_id})
                p["numeric_params"] = numeric
                p["params"] = dict(adapted_params)
                self.state["stats"]["adaptations"] += 1
                adapted = True
                self._event("adapt", pattern_id=pattern_id, env_id=env_id, to=numeric)
        self._event("accept", pattern_id=pattern_id, env_id=env_id, family=p["family"],
                    accepted=p["accepted"], reason=reason, adapted=adapted)
        # promotion to Memory A after two independent environment acceptances
        if p.get("status") != "ESTABLISHED" and p["accepted"] >= 2 and p["rejected"] <= p["accepted"]:
            old_bucket = None
            if pattern_id in self.state["memory_B"]:
                old_bucket = "memory_B"; p = self.state["memory_B"].pop(pattern_id)
            elif pattern_id in self.state["memory_A"]:
                old_bucket = "memory_A"; p = self.state["memory_A"].pop(pattern_id)
            p["status"] = "ESTABLISHED"
            self.state["memory_A"][pattern_id] = p
            self.state["stats"]["promotions"] += 1
            self._event("promote", pattern_id=pattern_id, env_id=env_id, memory="A",
                        accepted=p["accepted"], rejected=p["rejected"])
        else:
            self.persist()
        return p

    def record_reject(self, pattern_id: str, env_id: str, reason: str = "validation_failed") -> Optional[Dict[str, Any]]:
        p = self._find(pattern_id)
        if p is None:
            return None
        p["rejected"] = int(p.get("rejected", 0)) + 1
        p["counterexamples"].append({"env_id": env_id, "reason": reason, "run_id": self.run_id})
        p["counterexamples"] = p["counterexamples"][-40:]
        self.state["stats"]["rejected"] += 1
        self._event("reject", pattern_id=pattern_id, env_id=env_id, family=p["family"],
                    rejected=p["rejected"], reason=reason)
        if p["rejected"] >= 2 and p["rejected"] >= p.get("accepted", 0):
            p["status"] = "REVOKED"
            self.state["stats"]["revocations"] += 1
            self._event("revoke", pattern_id=pattern_id, env_id=env_id, family=p["family"],
                        rejected=p["rejected"], reason="repeated_validation_failure")
        self.persist()
        return p

    def revoke(self, pattern_id: str, env_id: str, reason: str = "adversarial_revalidation_failed") -> Optional[Dict[str, Any]]:
        p = self._find(pattern_id)
        if p is None:
            return None
        if p.get("status") != "REVOKED":
            p["status"] = "REVOKED"
            self.state["stats"]["revocations"] += 1
            self._event("revoke", pattern_id=pattern_id, env_id=env_id, family=p["family"],
                        rejected=p.get("rejected", 0), reason=reason)
        return p

    # ---------- diagnostics ----------
    def _find(self, pattern_id: str) -> Optional[Dict[str, Any]]:
        for bucket in ("memory_A", "memory_B"):
            if pattern_id in self.state[bucket]:
                return self.state[bucket][pattern_id]
        return None

    def summary(self) -> Dict[str, Any]:
        return {"schema_version": SCHEMA_VERSION, "path": str(self.path), "run_id": self.run_id,
                "memory_A_count": len(self.state["memory_A"]),
                "memory_B_count": len(self.state["memory_B"]),
                "stats": dict(self.state["stats"]),
                "event_counts": {ev: sum(1 for e in self.events if e["event"] == ev)
                                 for ev in sorted(set(e["event"] for e in self.events))},
                "events_total_in_run": len(self.events),
                "memory_A_sample": [{"id": p["id"], "family": p["family"], "params": p["numeric_params"],
                                     "accepted": p.get("accepted"), "environments": p.get("environments")}
                                    for p in list(self.state["memory_A"].values())[:10]],
                "memory_B_sample": [{"id": p["id"], "family": p["family"], "params": p["numeric_params"],
                                     "accepted": p.get("accepted"), "rejected": p.get("rejected"),
                                     "status": p.get("status")}
                                    for p in list(self.state["memory_B"].values())[:10]]}

    def inject_for_test(self, family: str, params: Dict[str, Any], schema: Dict[str, Any],
                        env_id: str = "test") -> Dict[str, Any]:
        return self.write_pattern(family, params, schema, env_id, source="injected_revocation_test")


class SimpleParameterCache(PersistentMechanismMemory):
    """Baseline B: simple parameterized exact-parameter cache.

    It stores family+parameter solutions and retrieves them only for exact schema and
    parameter matches; it has no evidence promotion, adaptation, quarantine lifecycle
    or adversarial challenge machinery (challenge is a no-op counter for instrumentation).
    """
    def write_pattern(self, family: str, params: Dict[str, Any], schema: Dict[str, Any],
                      env_id: str, var_types: Optional[Dict[str, str]] = None,
                      complexity: int = 3, initial: Optional[Sequence[Any]] = None,
                      source: str = "learned") -> Dict[str, Any]:
        key_schema = _schema_key(schema)
        numeric = {k: v for k, v in params.items() if isinstance(v, (int, float, bool)) and k != "initial_override"}
        for pid, p in self.state["memory_B"].items():
            if p.get("schema_key") == key_schema and p.get("family") == family and p.get("numeric_params") == numeric:
                if env_id not in p.setdefault("environments", []):
                    p["environments"].append(env_id)
                return p
        pid = "cache-" + uuid.uuid4().hex[:10]
        pattern = {"id": pid, "family": family, "numeric_params": numeric, "params": dict(params),
                   "schema": schema, "schema_key": key_schema, "var_types": dict(var_types or {}),
                   "initial": list(initial or []), "complexity": int(complexity), "source": "simple_cache",
                   "assumptions": ["exact schema and numeric parameter match"], "preconditions": ["exact cache key"],
                   "counterexamples": [], "environments": [env_id], "applications": 0, "challenges": 0,
                   "accepted": 0, "rejected": 0, "adaptations": [], "created_run": self.run_id,
                   "status": "CACHED"}
        self.state["memory_B"][pid] = pattern
        self.state["stats"]["writes"] += 1
        self._event("cache_write", pattern_id=pid, family=family, env_id=env_id, numeric_params=numeric)
        return pattern

    def retrieve(self, schema: Dict[str, Any], limit: int = 24) -> List[Dict[str, Any]]:
        key = _schema_key(schema); out = []
        for pid, p in self.state["memory_B"].items():
            if p.get("schema_key") == key and p.get("status") != "REVOKED":
                p["applications"] = int(p.get("applications", 0)) + 1
                out.append({"id": pid, "bucket": "cache", "score": 100.0 - p.get("complexity", 0) * 0.1,
                            "family": p["family"], "numeric_params": p["numeric_params"],
                            "initial": p.get("initial", []), "complexity": p.get("complexity", 3)})
                self.state["stats"]["retrievals"] += 1
                self._event("cache_retrieve", pattern_id=pid, family=p["family"], schema=schema)
        return out[:limit]

    def challenge(self, pattern_id: str, env_id: str) -> bool:
        p = self._find(pattern_id)
        if p is None: return False
        p["challenges"] = int(p.get("challenges", 0)) + 1
        self.state["stats"]["challenges"] += 1
        return True

    def record_accept(self, pattern_id: str, env_id: str, adapted_params: Optional[Dict[str, Any]] = None,
                      reason: str = "exact_cache_hit") -> Optional[Dict[str, Any]]:
        p = self._find(pattern_id)
        if p is None or p.get("status") == "REVOKED": return None
        p["accepted"] = int(p.get("accepted", 0)) + 1
        self.state["stats"]["accepted"] += 1
        self._event("cache_hit", pattern_id=pattern_id, env_id=env_id, family=p["family"])
        return p

    def record_reject(self, pattern_id: str, env_id: str, reason: str = "cache_mismatch") -> Optional[Dict[str, Any]]:
        p = self._find(pattern_id)
        if p is None: return None
        p["rejected"] = int(p.get("rejected", 0)) + 1
        p["status"] = "REVOKED"
        self.state["stats"]["rejected"] += 1
        self.state["stats"]["revocations"] += 1
        self._event("cache_evict", pattern_id=pattern_id, env_id=env_id, family=p["family"], reason=reason)
        return p

    def summary(self) -> Dict[str, Any]:
        d = super().summary()
        d["cache_kind"] = "simple_parameter_cache"
        return d
