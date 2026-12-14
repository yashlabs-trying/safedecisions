"""Independent 36-instance environment suite for AALpy evaluation.

Six families x six instances.  One frozen REALITY-QUAL World (copied verbatim
from the frozen evaluation workspace, sha256 recorded alongside) is wrapped in
each of the five non-state-machine families; the remaining instances are
lightweight parameterized variants with hidden ground-truth implementations.
"""
from __future__ import annotations

import random

from harness.core import GenericEnvironment
from environments.frozen_reality_qual_worlds import (
    Rejected,
    FSWorld,
    GitWorld,
    SQLiteWorld,
    SWEWorld,
    InfraWorld,
    DistributedWorld,
)


def _files(n: int) -> list[str]:
    return [f"f{i}" for i in range(n)]


class FrozenWorldEnv(GenericEnvironment):
    """Adapter around a frozen REALITY-QUAL World (read-only, unmodified)."""

    def __init__(self, name: str, family: str, world, seed: int = 0, tags: tuple[str, ...] = ()):
        self.world = world
        self._state = world.initial()
        super().__init__(name, family, seed=seed, tags=tags + ("frozen_reality_qual",),
                         parameters={"world_class": type(world).__name__})

    def _define_actions(self) -> list[str]:
        return list(self.world.labels())

    def _project(self, state) -> dict:
        return {"ok": True, "state": list(self.world.observe(state))}

    def _reset_impl(self):
        self._state = self.world.initial()
        return self._project(self._state)

    def _step_impl(self, action: str):
        try:
            ns = self.world.step(self._state, action)
            self._state = ns
            return self._project(self._state)
        except Rejected as e:
            out = self._project(self._state)
            out["ok"] = False
            out["error"] = str(e)
            return out

    def ground_truth_state(self):
        return list(self._state)


# ------------------------------------------------------------ state machines
class ToggleCounterEnv(GenericEnvironment):
    def _define_actions(self):
        return ["toggle", "inc", "reset"]

    def _reset_impl(self):
        self.toggle = False
        self.count = 0
        return self._obs_now("reset")

    def _obs_now(self, last):
        return {"last": last, "toggle": self.toggle, "count": self.count}

    def _step_impl(self, a):
        if a == "toggle":
            self.toggle = not self.toggle
            return self._obs_now("toggled")
        if a == "inc":
            self.count = (self.count + 1) % 3
            return self._obs_now("incremented")
        if a == "reset":
            self.toggle, self.count = False, 0
            return self._obs_now("reset")
        raise ValueError(a)

    def ground_truth_state(self):
        return (self.toggle, self.count)


class HiddenAfterThreeEnv(GenericEnvironment):
    def __init__(self, name="hidden_after_three", seed=0, threshold=3):
        self.threshold = threshold
        super().__init__(name, "state_machines", seed=seed, tags=("hidden_state", "finite_small"),
                         parameters={"threshold": threshold})

    def _define_actions(self):
        return ["activate", "query", "clear"]

    def _reset_impl(self):
        self.hidden = 0
        return {"last": "clear"}

    def _step_impl(self, a):
        if a == "activate":
            self.hidden = min(self.hidden + 1, self.threshold)
            return {"last": "alarm" if self.hidden >= self.threshold else "tick"}
        if a == "query":
            return {"last": "overdrive" if self.hidden >= self.threshold else "normal"}
        if a == "clear":
            self.hidden = 0
            return {"last": "clear"}
        raise ValueError(a)

    def ground_truth_state(self):
        return self.hidden


class ComboLockEnv(GenericEnvironment):
    def _define_actions(self):
        return ["press_a", "press_b", "reset"]

    def _reset_impl(self):
        self.progress = 0
        self.unlocked = False
        return self._obs_now("locked")

    def _obs_now(self, last):
        return {"last": last, "unlocked": self.unlocked}

    def _step_impl(self, a):
        if a == "reset":
            self.progress, self.unlocked = 0, False
            return self._obs_now("reset")
        if self.unlocked:
            return self._obs_now("already_open")
        expected = "a" if self.progress in (0, 1) else "b"
        pressed = "a" if a == "press_a" else "b"
        if pressed == expected:
            self.progress += 1
            if self.progress == 3:
                self.unlocked = True
                return self._obs_now("unlocked")
            return self._obs_now("accepted")
        self.progress = 0
        return self._obs_now("rejected")

    def ground_truth_state(self):
        return (self.progress, self.unlocked)


class UnboundedCounterEnv(GenericEnvironment):
    def __init__(self, name="unbounded_counter", seed=0):
        super().__init__(name, "state_machines", seed=seed, tags=("unbounded", "parameterized"),
                         parameters={})

    def _define_actions(self):
        return ["inc", "dec", "reset"]

    def _reset_impl(self):
        self.count = 0
        return {"count": self.count, "last": "reset"}

    def _step_impl(self, a):
        if a == "inc":
            self.count += 1
            return {"count": self.count, "last": "inc"}
        if a == "dec":
            if self.count == 0:
                return {"count": 0, "last": "reject"}
            self.count -= 1
            return {"count": self.count, "last": "dec"}
        if a == "reset":
            self.count = 0
            return {"count": 0, "last": "reset"}
        raise ValueError(a)

    def ground_truth_state(self):
        return self.count


class NondetFlakyEnv(GenericEnvironment):
    def __init__(self, name="nondet_flaky", seed=0, p_ok=0.75):
        self.p_ok = p_ok
        super().__init__(name, "state_machines", seed=seed,
                         tags=("nondeterministic", "stochastic"), parameters={"p_ok": p_ok})

    def _define_actions(self):
        return ["send", "flip", "reset"]

    def _reset_impl(self):
        self.good_mode = True
        return {"last": "ready", "mode": "good" if self.good_mode else "degraded"}

    def _step_impl(self, a):
        if a == "flip":
            self.good_mode = not self.good_mode
            return {"last": "flipped", "mode": "good" if self.good_mode else "degraded"}
        if a == "reset":
            self.good_mode = True
            return {"last": "ready", "mode": "good"}
        if a == "send":
            p = self.p_ok if self.good_mode else 1.0 - self.p_ok
            result = "ok" if self.rng.random() < p else "drop"
            return {"last": result, "mode": "good" if self.good_mode else "degraded"}
        raise ValueError(a)

    def ground_truth_state(self):
        return self.good_mode


class PolarityDriftEnv(GenericEnvironment):
    def __init__(self, name="polarity_drift", family="state_machines", seed=0, tags=(), parameters=None):
        self.drift_active = False
        super().__init__(name, family, seed=seed, tags=tags, parameters=parameters)

    def _define_actions(self):
        return ["inc", "dec", "read", "reset"]

    def _reset_impl(self):
        self.value = 0
        self.polarity = -1 if self.drift_active else 1
        return {"value": self.value, "last": "reset"}

    def _step_impl(self, a):
        if a == "inc":
            self.value = max(0, min(5, self.value + self.polarity))
            return {"value": self.value, "last": "inc"}
        if a == "dec":
            self.value = max(0, min(5, self.value - self.polarity))
            return {"value": self.value, "last": "dec"}
        if a == "read":
            return {"value": self.value, "last": "read"}
        if a == "reset":
            self.value = 0
            return {"value": self.value, "last": "reset"}
        raise ValueError(a)

    def _apply_drift(self):
        self.drift_active = True
        self.polarity = -1

    def ground_truth_state(self):
        return (self.value, self.polarity)


# -------------------------------------------------------------- filesystems
class ParamFSEnv(GenericEnvironment):
    def __init__(self, name, n_files=1, max_write=2, capacity=None, observe_permissions=True,
                 default_writable=True, seed=0):
        self.files = _files(n_files)
        self.max_write = max_write
        self.capacity = capacity
        self.observe_permissions = observe_permissions
        self.default_writable = default_writable
        super().__init__(name, "filesystems", seed=seed,
                         tags=tuple(t for t, c in [
                             ("finite_small", capacity is not None),
                             ("unbounded", capacity is None),
                             ("partial_obs", not observe_permissions),
                             ("parameterized", True),
                         ] if c),
                         parameters={"n_files": n_files, "max_write": max_write,
                                     "capacity": capacity, "observe_permissions": observe_permissions})

    def _define_actions(self):
        acts = []
        for f in self.files:
            for k in range(1, self.max_write + 1):
                acts.append(f"write({f},{k})")
        for f in self.files:
            acts.extend([f"chmod_ro({f})", f"chmod_rw({f})", f"delete({f})"])
        return acts

    def _reset_impl(self):
        self.state = {f: {"exists": False, "size": 0, "writable": self.default_writable}
                      for f in self.files}
        return self._project("reset")

    def _project(self, last="step", ok=True, error=None):
        files = {}
        for f in self.files:
            d = self.state[f]
            item = {"exists": d["exists"], "size": d["size"] if d["exists"] else 0}
            if self.observe_permissions:
                item["writable"] = d["writable"] if d["exists"] else None
            files[f] = item
        out = {"ok": ok, "last": last, "files": files,
               "total": sum(d["size"] for d in self.state.values())}
        if error:
            out["error"] = error
        return out

    def _step_impl(self, a):
        name, rest = a.split("(")
        args = rest[:-1].split(",")
        f = args[0]
        d = self.state[f]
        if name == "write":
            n = int(args[1])
            if d["exists"] and not d["writable"]:
                return self._project("write", False, "EACCES")
            if self.capacity is not None and d["size"] + n > self.capacity:
                return self._project("write", False, "ENOSPC")
            if not d["exists"]:
                d["exists"] = True
                d["writable"] = self.default_writable
                d["size"] = n
            else:
                d["size"] += n
            return self._project("write", True)
        if name == "chmod_ro":
            if not d["exists"]:
                return self._project("chmod_ro", False, "ENOENT")
            d["writable"] = False
            return self._project("chmod_ro", True)
        if name == "chmod_rw":
            if not d["exists"]:
                return self._project("chmod_rw", False, "ENOENT")
            d["writable"] = True
            return self._project("chmod_rw", True)
        if name == "delete":
            if not d["exists"]:
                return self._project("delete", False, "ENOENT")
            d["exists"] = False
            d["size"] = 0
            d["writable"] = self.default_writable
            return self._project("delete", True)
        raise ValueError(a)

    def ground_truth_state(self):
        return {f: dict(v) for f, v in self.state.items()}


# ---------------------------------------------------------------- databases
class ParamDBEnv(GenericEnvironment):
    def __init__(self, name, n_items=1, qty_max=1, trigger=True, transactions=False,
                 seed=0):
        self.items = _files(n_items)
        self.qty_max = qty_max
        self.trigger = trigger
        self.transactions = transactions
        super().__init__(name, "databases", seed=seed,
                         tags=("finite_small", "parameterized") + (("transactional",) if transactions else ()),
                         parameters={"n_items": n_items, "qty_max": qty_max,
                                     "trigger": trigger, "transactions": transactions})

    def _define_actions(self):
        acts = []
        for i in self.items:
            for q in range(self.qty_max + 1):
                acts.append(f"add({i},{q})")
        for i in self.items:
            for q in range(self.qty_max + 1):
                acts.append(f"set_qty({i},{q})")
        for i in self.items:
            acts.append(f"remove({i})")
        acts += ["drop_user", "add_user"]
        if self.transactions:
            acts += ["begin", "commit", "rollback"]
        return acts

    def _reset_impl(self):
        self.rows = {i: None for i in self.items}
        self.user = True
        self.txn = None
        return self._project("reset")

    def _project(self, last="step", ok=True, error=None):
        out = {"ok": ok, "last": last, "user": self.user, "in_txn": self.txn is not None,
               "rows": {i: self.rows[i] for i in self.items},
               "count": sum(1 for v in self.rows.values() if v is not None),
               "total": sum(v for v in self.rows.values() if v is not None)}
        if error:
            out["error"] = error
        return out

    def _step_impl(self, a):
        if a == "drop_user":
            if not self.user:
                return self._project("drop_user", False, "already_inactive")
            self.user = False
            return self._project("drop_user", True)
        if a == "add_user":
            if self.user:
                return self._project("add_user", False, "already_active")
            self.user = True
            return self._project("add_user", True)
        if a == "begin":
            if not self.transactions:
                return self._project(a, False, "unsupported")
            if self.txn is not None:
                return self._project(a, False, "txn_active")
            self.txn = ({i: self.rows[i] for i in self.items}, self.user)
            return self._project(a, True)
        if a == "commit":
            if self.txn is None:
                return self._project(a, False, "no_txn")
            self.txn = None
            return self._project(a, True)
        if a == "rollback":
            if self.txn is None:
                return self._project(a, False, "no_txn")
            rows, user = self.txn
            self.rows = dict(rows)
            self.user = user
            self.txn = None
            return self._project(a, True)
        name, rest = a.split("(")
        args = rest[:-1].split(",")
        i = args[0]
        if name == "add":
            q = int(args[1])
            if self.rows[i] is not None:
                return self._project("add", False, "UNIQUE")
            if self.trigger and not self.user:
                return self._project("add", False, "FK_TRIGGER")
            self.rows[i] = q
            return self._project("add", True)
        if name == "set_qty":
            q = int(args[1])
            if self.rows[i] is None:
                return self._project("set_qty", False, "NO_ROW")
            self.rows[i] = q
            return self._project("set_qty", True)
        if name == "remove":
            if self.rows[i] is None:
                return self._project("remove", False, "NO_ROW")
            self.rows[i] = None
            return self._project("remove", True)
        raise ValueError(a)

    def ground_truth_state(self):
        return (dict(self.rows), self.user, self.txn is not None)


# ---------------------------------------------------------- software systems
class ParamSWEEnv(GenericEnvironment):
    def __init__(self, name, deps_needed=1, require_config=True, require_order=False, seed=0):
        self.deps_needed = deps_needed
        self.require_config = require_config
        self.require_order = require_order
        super().__init__(name, "software_systems", seed=seed,
                         tags=("finite_small", "parameterized"),
                         parameters={"deps_needed": deps_needed, "require_config": require_config,
                                     "require_order": require_order})

    def _define_actions(self):
        return ["patch", "configure", "install_dep", "run_tests", "reset"]

    def _reset_impl(self):
        self.fixed = False
        self.configured = False
        self.dep_count = 0
        self.last_pass = False
        self.runs = 0
        self.order_ok = not self.require_order
        return self._project("reset")

    def _project(self, last="step", ok=True, error=None):
        out = {"ok": ok, "last": last, "last_pass": self.last_pass,
               "ready": self.fixed and self.configured and self.dep_count >= self.deps_needed}
        if error:
            out["error"] = error
        return out

    def _step_impl(self, a):
        if a == "reset":
            self.fixed = self.configured = False
            self.dep_count = 0
            self.last_pass = False
            self.runs = 0
            self.order_ok = not self.require_order
            return self._project("reset")
        if a == "patch":
            if self.fixed:
                return self._project("patch", False, "already_fixed")
            self.fixed = True
            return self._project("patch", True)
        if a == "configure":
            if self.require_order and not self.fixed:
                self.order_ok = False
            if self.configured:
                return self._project("configure", False, "already_configured")
            self.configured = True
            return self._project("configure", True)
        if a == "install_dep":
            if self.dep_count >= self.deps_needed:
                return self._project("install_dep", False, "already_installed")
            self.dep_count += 1
            return self._project("install_dep", True)
        if a == "run_tests":
            self.runs += 1
            passed = (self.fixed and self.dep_count >= self.deps_needed and self.order_ok
                      and (self.configured if self.require_config else True))
            self.last_pass = passed
            return self._project("run_tests", True)
        raise ValueError(a)

    def ground_truth_state(self):
        return (self.fixed, self.configured, self.dep_count, self.last_pass, self.runs, self.order_ok)


# ------------------------------------------------------- resource management
class ParamResourceEnv(GenericEnvironment):
    def __init__(self, name, cap_per_replica=2, initial_replicas=1, max_replicas=3,
                 threshold=None, hidden_mode=False, seed=0):
        self.cap_per_replica = cap_per_replica
        self.initial_replicas = initial_replicas
        self.max_replicas = max_replicas
        self.threshold = threshold
        self.hidden_mode = hidden_mode
        super().__init__(name, "resource_management", seed=seed,
                         tags=("finite_small", "parameterized") + (("hidden_state",) if hidden_mode else ()),
                         parameters={"cap_per_replica": cap_per_replica,
                                     "initial_replicas": initial_replicas,
                                     "max_replicas": max_replicas, "threshold": threshold,
                                     "hidden_mode": hidden_mode})

    def _define_actions(self):
        return ["alloc", "alloc2", "free", "scale_up", "scale_down", "mode_toggle"]

    def _reset_impl(self):
        self.used = 0
        self.replicas = self.initial_replicas
        self.mode = 0
        return self._project("reset")

    def _project(self, last="step", ok=True, error=None):
        capacity = self.replicas * self.cap_per_replica * (2 if (self.hidden_mode and self.mode == 1) else 1)
        out = {"ok": ok, "last": last, "used": self.used, "replicas": self.replicas,
               "sample": self.rng.randrange(0, 3) if False else 0}
        if not self.hidden_mode:
            out["mode"] = self.mode
            out["capacity"] = capacity
        if error:
            out["error"] = error
        return out

    def _capacity(self):
        return self.replicas * self.cap_per_replica * (2 if (self.hidden_mode and self.mode == 1) else 1)

    def _step_impl(self, a):
        if a == "mode_toggle":
            self.mode = 1 - self.mode
            return self._project("mode_toggle", True)
        if a == "alloc":
            if self.used + 1 > self._capacity():
                return self._project("alloc", False, "CAPACITY")
            self.used += 1
            return self._project("alloc", True)
        if a == "alloc2":
            if self.used + 2 > self._capacity():
                return self._project("alloc2", False, "CAPACITY")
            self.used += 2
            return self._project("alloc2", True)
        if a == "free":
            if self.used <= 0:
                return self._project("free", False, "EMPTY")
            self.used -= 1
            return self._project("free", True)
        if a == "scale_up":
            if self.replicas >= self.max_replicas:
                return self._project("scale_up", False, "MAX")
            self.replicas += 1
            return self._project("scale_up", True)
        if a == "scale_down":
            if self.replicas <= 1:
                return self._project("scale_down", False, "MIN")
            if self.used > (self.replicas - 1) * self.cap_per_replica * (2 if (self.hidden_mode and self.mode == 1) else 1):
                return self._project("scale_down", False, "IN_USE")
            self.replicas -= 1
            return self._project("scale_down", True)
        raise ValueError(a)

    def ground_truth_state(self):
        return (self.used, self.replicas, self.mode)


# ---------------------------------------------------- distributed workflows
class ParamQueueEnv(GenericEnvironment):
    def __init__(self, name, delay=2, queue_cap=None, done_mod=4, hide_cooldown=False,
                 worker_up=True, seed=0):
        self.delay = delay
        self.queue_cap = queue_cap
        self.done_mod = done_mod
        self.hide_cooldown = hide_cooldown
        self.worker_initial = worker_up
        super().__init__(name, "distributed_workflows", seed=seed,
                         tags=tuple(t for t, c in [
                             ("finite_small", queue_cap is not None and done_mod is not None),
                             ("unbounded", queue_cap is None or done_mod is None),
                             ("partial_obs", hide_cooldown),
                             ("parameterized", True),
                             ("delayed_effect", delay > 1),
                         ] if c),
                         parameters={"delay": delay, "queue_cap": queue_cap,
                                     "done_mod": done_mod, "hide_cooldown": hide_cooldown})

    def _define_actions(self):
        return ["enqueue", "process", "start_worker", "stop_worker", "reset"]

    def _reset_impl(self):
        self.q = 0
        self.done = 0
        self.cooldown = 0
        self.worker = self.worker_initial
        return self._project("reset")

    def _project(self, last="step", ok=True, error=None):
        out = {"ok": ok, "last": last, "queued": self.q, "done": self.done, "worker": self.worker}
        if not self.hide_cooldown:
            out["cooldown"] = self.cooldown
        if error:
            out["error"] = error
        return out

    def _step_impl(self, a):
        if a == "reset":
            self.q = 0
            self.done = 0
            self.cooldown = 0
            self.worker = self.worker_initial
            return self._project("reset")
        if a == "enqueue":
            if self.queue_cap is not None and self.q >= self.queue_cap:
                return self._project("enqueue", False, "QUEUE_FULL")
            self.q += 1
            self.cooldown += self.delay
            return self._project("enqueue", True)
        if a == "process":
            if not self.worker:
                return self._project("process", False, "NO_WORKER")
            if self.q <= 0:
                return self._project("process", False, "EMPTY")
            if self.cooldown > 0:
                self.cooldown -= 1
                return self._project("process", True)
            self.q -= 1
            self.done = (self.done + 1) % self.done_mod if self.done_mod else self.done + 1
            return self._project("process", True)
        if a == "start_worker":
            if self.worker:
                return self._project("start_worker", False, "ALREADY_UP")
            self.worker = True
            return self._project("start_worker", True)
        if a == "stop_worker":
            if not self.worker:
                return self._project("stop_worker", False, "ALREADY_DOWN")
            self.worker = False
            return self._project("stop_worker", True)
        raise ValueError(a)

    def ground_truth_state(self):
        return (self.q, self.done, self.cooldown, self.worker)


def build_suite(seed: int = 20261214) -> list[GenericEnvironment]:
    suite: list[GenericEnvironment] = []
    # State machines (6 custom)
    suite += [
        ToggleCounterEnv("sm_toggle_counter", "state_machines", seed=seed, tags=("finite_small",)),
        HiddenAfterThreeEnv("sm_hidden_after_three", seed=seed, threshold=3),
        ComboLockEnv("sm_combo_lock", "state_machines", seed=seed, tags=("finite_small",)),
        UnboundedCounterEnv("sm_unbounded_counter", seed=seed),
        NondetFlakyEnv("sm_nondet_flaky", seed=seed, p_ok=0.75),
        PolarityDriftEnv("sm_polarity_drift", "state_machines", seed=seed, tags=("drift", "finite_small")),
    ]
    # Filesystems: frozen + 5 variants
    suite.append(FrozenWorldEnv("fs_frozen_reality_qual", "filesystems", FSWorld(), seed=seed,
                                tags=("unbounded", "large_alphabet")))
    suite += [
        ParamFSEnv("fs_v1_cap3", n_files=1, max_write=2, capacity=3, seed=seed),
        ParamFSEnv("fs_v2_unbounded", n_files=1, max_write=2, capacity=None, seed=seed),
        ParamFSEnv("fs_v3_two_files_cap4", n_files=2, max_write=1, capacity=4, seed=seed),
        ParamFSEnv("fs_v4_two_files_unbounded", n_files=2, max_write=2, capacity=None, seed=seed),
        ParamFSEnv("fs_v5_hidden_perms", n_files=2, max_write=2, capacity=6, observe_permissions=False, seed=seed),
    ]
    # Databases: frozen + 5 variants
    suite.append(FrozenWorldEnv("db_frozen_sqlite", "databases", SQLiteWorld(), seed=seed,
                                tags=("large_alphabet", "finite_small")))
    suite += [
        ParamDBEnv("db_v1_basic", n_items=1, qty_max=1, trigger=True, transactions=False, seed=seed),
        ParamDBEnv("db_v2_no_trigger", n_items=1, qty_max=2, trigger=False, transactions=False, seed=seed),
        ParamDBEnv("db_v3_txn", n_items=1, qty_max=1, trigger=True, transactions=True, seed=seed),
        ParamDBEnv("db_v4_two_rows", n_items=2, qty_max=1, trigger=True, transactions=False, seed=seed),
        ParamDBEnv("db_v5_txn_no_trigger", n_items=1, qty_max=2, trigger=False, transactions=True, seed=seed),
    ]
    # Software systems: GitWorld + SWEWorld + 4 variants
    suite.append(FrozenWorldEnv("sw_frozen_git", "software_systems", GitWorld(), seed=seed,
                                tags=("unbounded", "finite_small")))
    suite.append(FrozenWorldEnv("sw_frozen_swe", "software_systems", SWEWorld(), seed=seed,
                                tags=("finite_small",)))
    suite += [
        ParamSWEEnv("sw_v1_require_config", deps_needed=1, require_config=True, seed=seed),
        ParamSWEEnv("sw_v2_no_config", deps_needed=1, require_config=False, seed=seed),
        ParamSWEEnv("sw_v3_two_deps", deps_needed=2, require_config=True, seed=seed),
        ParamSWEEnv("sw_v4_order_matters", deps_needed=1, require_config=True, require_order=True, seed=seed),
    ]
    # Resource management: InfraWorld + 5 variants
    suite.append(FrozenWorldEnv("res_frozen_infra", "resource_management", InfraWorld(), seed=seed,
                                tags=("large_alphabet", "finite_small")))
    suite += [
        ParamResourceEnv("res_v1_cap2", cap_per_replica=2, initial_replicas=1, max_replicas=3, seed=seed),
        ParamResourceEnv("res_v2_cap1", cap_per_replica=1, initial_replicas=2, max_replicas=4, seed=seed),
        ParamResourceEnv("res_v3_threshold", cap_per_replica=2, initial_replicas=1, max_replicas=2,
                         threshold=2, seed=seed),
        ParamResourceEnv("res_v4_hidden_mode", cap_per_replica=1, initial_replicas=1, max_replicas=3,
                         hidden_mode=True, seed=seed),
        ParamResourceEnv("res_v5_high_cap", cap_per_replica=3, initial_replicas=1, max_replicas=3, seed=seed),
    ]
    # Distributed workflows: DistributedWorld + 5 variants
    suite.append(FrozenWorldEnv("dist_frozen_dist", "distributed_workflows", DistributedWorld(), seed=seed,
                                tags=("unbounded", "delayed_effect")))
    suite += [
        ParamQueueEnv("dist_v1_delay2", delay=2, queue_cap=3, done_mod=4, seed=seed),
        ParamQueueEnv("dist_v2_delay1", delay=1, queue_cap=3, done_mod=4, seed=seed),
        ParamQueueEnv("dist_v3_delay3_hidden", delay=3, queue_cap=2, done_mod=4, hide_cooldown=True, seed=seed),
        ParamQueueEnv("dist_v4_unbounded", delay=2, queue_cap=None, done_mod=None, seed=seed),
        ParamQueueEnv("dist_v5_worker_down", delay=2, queue_cap=3, done_mod=4, worker_up=False, seed=seed),
    ]
    assert len(suite) == 36, len(suite)
    return suite


def suite_by_name(suite=None):
    return {e.name: e for e in (suite or build_suite())}


if __name__ == "__main__":
    s = build_suite()
    for e in s:
        print(e.name, e.family, len(e.available_actions()), e.tags)
