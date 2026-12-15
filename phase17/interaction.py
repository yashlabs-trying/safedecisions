"""Component A: generic environment interaction without environmental semantics.

The adapter exposes observations, available operations, execution, reset and optional
snapshot/restore. It never encodes transition rules. Every call, including metadata
inspection and reset, is counted so observation-efficiency claims include all real
queries.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class Outcome:
    state: Tuple[Any, ...]
    accepted: bool
    reward: Any = None
    terminated: bool = False
    invariants: Tuple[bool, ...] = ()
    error: Optional[str] = None


@dataclass
class Counters:
    inspections: int = 0
    observations: int = 0
    resets: int = 0
    snapshots: int = 0
    restores: int = 0
    actions: int = 0
    metadata_queries: int = 0

    def total(self) -> int:
        return (
            self.inspections
            + self.observations
            + self.resets
            + self.snapshots
            + self.restores
            + self.actions
            + self.metadata_queries
        )

    def action_cost(self) -> int:
        return self.actions

    def as_dict(self) -> Dict[str, int]:
        d = dict(self.__dict__)
        d["total"] = self.total()
        return d


class GenericEnvironment:
    """Minimal environment protocol implemented by fixtures and in-memory worlds."""

    capabilities = {
        "inspect": True,
        "observe": True,
        "execute": True,
        "reset": True,
        "snapshot": True,
        "restore": True,
    }

    def initial(self) -> Tuple[Any, ...]:
        raise NotImplementedError

    def labels(self) -> List[str]:
        raise NotImplementedError

    def try_step(self, state: Tuple[Any, ...], label: str):
        """Return (next_state, accepted)."""
        raise NotImplementedError

    def reward(self, state: Tuple[Any, ...]) -> Any:
        return 0.0

    def terminated(self, state: Tuple[Any, ...]) -> bool:
        return False

    def invariants(self, state: Tuple[Any, ...]) -> Tuple[bool, ...]:
        return ()

    def observe_state(self, state: Tuple[Any, ...]) -> Tuple[Any, ...]:
        return tuple(state)

    def metadata(self) -> Dict[str, Any]:
        return {"capabilities": dict(self.capabilities)}


class InMemoryWorld(GenericEnvironment):
    """Wraps a REALITY-QUAL style Python world object without importing its rules."""

    def __init__(self, world: Any, family: Optional[str] = None, seed: Optional[int] = None):
        self.world = world
        self.family = family or getattr(world, "family", type(world).__name__)
        self.seed = seed

    def initial(self):
        return tuple(self.world.initial())

    def labels(self):
        return list(self.world.labels())

    def try_step(self, state, label):
        ns, ok = self.world.try_step(list(state), label)
        if not ok or ns is None:
            return tuple(state), False
        return tuple(ns), True

    def reward(self, state):
        return self.world.reward(list(state))

    def terminated(self, state):
        return bool(self.world.terminated(list(state)))

    def invariants(self, state):
        return tuple(bool(x) for x in self.world.invariants(list(state)))

    def metadata(self):
        return {
            "capabilities": dict(self.capabilities),
            "family": self.family,
            "seed": self.seed,
            "n_labels": len(self.labels()),
        }


class InteractionAdapter:
    """Stateful interaction adapter over a GenericEnvironment."""

    def __init__(self, env: GenericEnvironment, mode: str = "black-box"):
        if mode not in ("black-box", "grey-box", "white-box"):
            raise ValueError("mode must be black-box, grey-box or white-box")
        self.env = env
        self.mode = mode
        self.counters = Counters()
        self._state = self._fresh_initial()
        self._supports_snapshot = bool(env.capabilities.get("snapshot", False))
        self._supports_restore = bool(env.capabilities.get("restore", False))
        self.log: List[Dict[str, Any]] = []
        self.sequence = 0

    def _fresh_initial(self):
        st = tuple(self.env.initial())
        return st

    def capabilities(self) -> Dict[str, bool]:
        self.counters.metadata_queries += 1
        return dict(self.env.capabilities)

    def inspect(self) -> Dict[str, Any]:
        """Return only interface-level metadata, never transition semantics."""
        self.counters.inspections += 1
        meta = {
            "mode": self.mode,
            "actions": self.available_actions(),
            "capabilities": dict(self.env.capabilities),
        }
        if self.mode in ("grey-box", "white-box"):
            env_meta = self.env.metadata()
            meta["metadata"] = {
                "n_actions": env_meta.get("n_labels", len(meta["actions"])),
                "family": env_meta.get("family") if self.mode == "white-box" else None,
            }
        return meta

    def reset(self) -> Tuple[Any, ...]:
        self.counters.resets += 1
        self._state = self._fresh_initial()
        return self.observe()

    def observe(self) -> Tuple[Any, ...]:
        self.counters.observations += 1
        return tuple(self.env.observe_state(self._state))

    def available_actions(self) -> List[str]:
        self.counters.metadata_queries += 1
        return list(self.env.labels())

    def execute(self, action: str) -> Outcome:
        self.counters.actions += 1
        self.sequence += 1
        before = self._state
        nxt, accepted = self.env.try_step(before, action)
        if accepted:
            self._state = tuple(nxt)
        else:
            self._state = before
        out = Outcome(
            state=tuple(self._state),
            accepted=bool(accepted),
            reward=self.env.reward(self._state),
            terminated=self.env.terminated(self._state),
            invariants=self.env.invariants(self._state),
        )
        self.log.append(
            {
                "seq": self.sequence,
                "action": action,
                "before": list(before),
                "after": list(out.state),
                "accepted": out.accepted,
            }
        )
        return out

    def snapshot(self):
        if not self._supports_snapshot:
            raise NotImplementedError("snapshot not supported")
        self.counters.snapshots += 1
        return copy.deepcopy(self._state)

    def restore(self, snap):
        if not self._supports_restore:
            raise NotImplementedError("restore not supported")
        self.counters.restores += 1
        self._state = tuple(copy.deepcopy(snap))

    def state(self) -> Tuple[Any, ...]:
        return self._state

    def reset_to(self, state: Tuple[Any, ...]):
        """Used only by adapters that explicitly support state snapshot/restore."""
        if not (self._supports_snapshot and self._supports_restore):
            self.reset()
            return
        if self._state != tuple(state):
            self.restore(tuple(state))
        else:
            self.restores += 0
