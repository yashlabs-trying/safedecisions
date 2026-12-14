"""Dedicated hidden-state / delayed-effect worlds for Test E."""
from __future__ import annotations

from harness.core import GenericEnvironment


class HiddenResourceModeEnv(GenericEnvironment):
    """Capacity doubles after a hidden calibration toggle; observations hide mode/capacity."""

    def __init__(self, name="hidden_resource_mode", seed=0):
        super().__init__(name, "hidden_state", seed=seed, tags=("hidden_state", "finite_small"))

    def _define_actions(self):
        return ["alloc", "free", "toggle_boost", "query"]

    def _reset_impl(self):
        self.used = 0
        self.boost = 0
        return {"last": "reset", "ok": True, "used": 0}

    def _capacity(self):
        return 2 * (2 if self.boost else 1)

    def _step_impl(self, a):
        if a == "toggle_boost":
            self.boost = 1 - self.boost
            return {"last": "toggle_boost", "ok": True, "used": self.used}
        if a == "alloc":
            if self.used >= self._capacity():
                return {"last": "alloc", "ok": False, "used": self.used, "error": "CAPACITY"}
            self.used += 1
            return {"last": "alloc", "ok": True, "used": self.used}
        if a == "free":
            if self.used <= 0:
                return {"last": "free", "ok": False, "used": 0, "error": "EMPTY"}
            self.used -= 1
            return {"last": "free", "ok": True, "used": self.used}
        if a == "query":
            return {"last": "query", "ok": True, "used": self.used, "headroom": self._capacity() - self.used}
        raise ValueError(a)

    def ground_truth_state(self):
        return (self.used, self.boost)


class TransactionHistoryEnv(GenericEnvironment):
    """Stage/commit/rollback; visible output hides staged changes until commit/rollback."""

    def __init__(self, name="transaction_history", seed=0):
        super().__init__(name, "hidden_state", seed=seed, tags=("hidden_state", "finite_small"))

    def _define_actions(self):
        return ["stage", "commit", "rollback", "reset"]

    def _reset_impl(self):
        self.committed = 0
        self.staged = 0
        return {"last": "reset", "ok": True, "committed": 0}

    def _step_impl(self, a):
        if a == "reset":
            self.committed = 0
            self.staged = 0
            return {"last": "reset", "ok": True, "committed": 0}
        if a == "stage":
            self.staged = (self.staged + 1) % 4
            return {"last": "stage", "ok": True, "committed": self.committed}
        if a == "commit":
            self.committed = self.staged
            return {"last": "commit", "ok": True, "committed": self.committed}
        if a == "rollback":
            self.staged = self.committed
            return {"last": "rollback", "ok": True, "committed": self.committed}
        raise ValueError(a)

    def ground_truth_state(self):
        return (self.committed, self.staged)


class DelayedEffectEnv(GenericEnvironment):
    """Enqueue starts a hidden cooldown; only after cooldown expires does process complete."""

    def __init__(self, name="delayed_effect", seed=0, delay=3):
        self.delay = delay
        super().__init__(name, "hidden_state", seed=seed, tags=("hidden_state", "delayed_effect", "finite_small"),
                         parameters={"delay": delay})

    def _define_actions(self):
        return ["enqueue", "process", "reset"]

    def _reset_impl(self):
        self.queued = 0
        self.done = 0
        self.cooldown = 0
        return {"last": "reset", "ok": True, "done": 0}

    def _step_impl(self, a):
        if a == "reset":
            self.queued = 0
            self.done = 0
            self.cooldown = 0
            return {"last": "reset", "ok": True, "done": 0}
        if a == "enqueue":
            if self.queued >= 1:
                return {"last": "enqueue", "ok": False, "done": self.done, "error": "FULL"}
            self.queued += 1
            self.cooldown += self.delay
            return {"last": "enqueue", "ok": True, "done": self.done}
        if a == "process":
            if self.queued <= 0:
                return {"last": "process", "ok": False, "done": self.done, "error": "EMPTY"}
            if self.cooldown > 0:
                self.cooldown -= 1
                return {"last": "process", "ok": True, "done": self.done}
            self.queued -= 1
            self.done = (self.done + 1) % 4
            return {"last": "process", "ok": True, "done": self.done}
        raise ValueError(a)

    def ground_truth_state(self):
        return (self.queued, self.done, self.cooldown)


class UnobservableHiddenEnv(GenericEnvironment):
    """Hidden counter never affects any observable output."""

    def __init__(self, name="unobservable_hidden", seed=0):
        super().__init__(name, "hidden_state", seed=seed, tags=("hidden_state", "indistinguishable"))

    def _define_actions(self):
        return ["tick", "query"]

    def _reset_impl(self):
        self.hidden = 0
        return {"last": "ok", "ok": True}

    def _step_impl(self, a):
        if a == "tick":
            self.hidden += 1
        elif a != "query":
            raise ValueError(a)
        return {"last": "ok", "ok": True}

    def ground_truth_state(self):
        return self.hidden
