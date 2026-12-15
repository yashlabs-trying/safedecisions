"""Phase 20 controlled benchmark worlds and observation adapter.

This is new experimental code. It does not modify phase17 production modules.
The mechanisms never receive env_id/category/split/kind; only the benchmark runner
uses those fields for aggregation and held-out evaluation.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Tuple

from phase17.interaction import Counters, GenericEnvironment, Outcome


# ---------------------------------------------------------------------------
# World definitions: 24 deterministic environments, 6 per category.
# 3 dev and 3 fresh held-out mechanisms per category (12/24 = 50% held-out).
# State tuples are scalar ints/bools. Hidden kinds observe a prefix only.
# ---------------------------------------------------------------------------

ENV_SPECS: List[Dict[str, Any]] = [
    # ---------------- familiar_structure (3 dev + 3 held-out) ----------------
    {
        "id": "p20_fam_dev_counter", "category": "familiar_structure", "split": "dev",
        "kind": "fam_counter", "labels": ["inc", "toggle", "reset"],
        "initial": (0, False), "observe_n": 2,
    },
    {
        "id": "p20_fam_dev_door", "category": "familiar_structure", "split": "dev",
        "kind": "fam_door", "labels": ["pick", "unlock", "open", "close"],
        "initial": (False, False, False), "observe_n": 3,
    },
    {
        "id": "p20_fam_dev_switch", "category": "familiar_structure", "split": "dev",
        "kind": "fam_switch", "labels": ["toggle", "enable", "disable"],
        "initial": (False, False), "observe_n": 2,
    },
    {
        "id": "p20_fam_ho_energy", "category": "familiar_structure", "split": "holdout",
        "kind": "fam_energy", "labels": ["charge", "use", "activate", "deactivate"],
        "initial": (2, False), "observe_n": 2,
    },
    {
        "id": "p20_fam_ho_latch", "category": "familiar_structure", "split": "holdout",
        "kind": "fam_latch", "labels": ["set_a", "set_b", "clear"],
        "initial": (False, False, 0), "observe_n": 3,
    },
    {
        "id": "p20_fam_ho_grid", "category": "familiar_structure", "split": "holdout",
        "kind": "fam_grid", "labels": ["inc_x", "inc_y", "flip", "zero"],
        "initial": (0, 0, False), "observe_n": 3,
    },
    # ---------------- unfamiliar_mechanisms (3 dev + 3 held-out) ----------------
    {
        "id": "p20_unf_dev_mod", "category": "unfamiliar_mechanisms", "split": "dev",
        "kind": "unf_mod", "labels": ["advance", "swap", "reset"],
        "initial": (0, 0), "observe_n": 2,
    },
    {
        "id": "p20_unf_dev_coupled", "category": "unfamiliar_mechanisms", "split": "dev",
        "kind": "unf_coupled", "labels": ["step", "couple", "reset"],
        "initial": (1, 2, 3), "observe_n": 3,
    },
    {
        "id": "p20_unf_dev_square", "category": "unfamiliar_mechanisms", "split": "dev",
        "kind": "unf_square", "labels": ["square", "add", "reset"],
        "initial": (1, 0), "observe_n": 2,
    },
    {
        "id": "p20_unf_ho_entity", "category": "unfamiliar_mechanisms", "split": "holdout",
        "kind": "unf_entity", "labels": ["create0", "grant0", "write0", "create1", "grant1", "write1"],
        "initial": (0, 0, 0, 0, 0), "observe_n": 5,
    },
    {
        "id": "p20_unf_ho_threshold", "category": "unfamiliar_mechanisms", "split": "holdout",
        "kind": "unf_threshold", "labels": ["bump", "drop", "ack", "reset"],
        "initial": (0, False, False), "observe_n": 3,
    },
    {
        "id": "p20_unf_ho_unique", "category": "unfamiliar_mechanisms", "split": "holdout",
        "kind": "unf_unique", "labels": ["put_a", "put_b", "put_c", "clear"],
        "initial": (0, 0, 0), "observe_n": 3,
    },
    # ---------------- hidden_latent (3 dev + 3 held-out) ----------------
    {
        "id": "p20_hid_dev_counter", "category": "hidden_latent", "split": "dev",
        "kind": "hid_counter", "labels": ["inc", "claim", "reset"],
        "initial": (0, 0), "observe_n": 1,
    },
    {
        "id": "p20_hid_dev_gate", "category": "hidden_latent", "split": "dev",
        "kind": "hid_gate", "labels": ["press", "pulse", "reset"],
        "initial": (0, False), "observe_n": 1,
    },
    {
        "id": "p20_hid_dev_mode", "category": "hidden_latent", "split": "dev",
        "kind": "hid_mode", "labels": ["step", "switch", "reset"],
        "initial": (0, 0), "observe_n": 1,
    },
    {
        "id": "p20_hid_ho_resource", "category": "hidden_latent", "split": "holdout",
        "kind": "hid_resource", "labels": ["work", "rest", "reset"],
        "initial": (0, 2), "observe_n": 1,
    },
    {
        "id": "p20_hid_ho_delay", "category": "hidden_latent", "split": "holdout",
        "kind": "hid_delay", "labels": ["send", "tick", "clear"],
        "initial": (0, 0, 0), "observe_n": 1,
    },
    {
        "id": "p20_hid_ho_parity", "category": "hidden_latent", "split": "holdout",
        "kind": "hid_parity", "labels": ["gain", "bonus", "reset"],
        "initial": (0, 0), "observe_n": 1,
    },
    # ---------------- interacting_rules (3 dev + 3 held-out) ----------------
    {
        "id": "p20_int_dev_lock", "category": "interacting_rules", "split": "dev",
        "kind": "int_lock", "labels": ["get_key", "unlock", "open", "close", "drop"],
        "initial": (False, False, False), "observe_n": 3,
    },
    {
        "id": "p20_int_dev_produce", "category": "interacting_rules", "split": "dev",
        "kind": "int_produce", "labels": ["charge", "power", "mine", "smelt"],
        "initial": (2, 0, 0, False), "observe_n": 4,
    },
    {
        "id": "p20_int_dev_gears", "category": "interacting_rules", "split": "dev",
        "kind": "int_gears", "labels": ["prime", "turn", "engage", "reset"],
        "initial": (0, 0, 0, False), "observe_n": 4,
    },
    {
        "id": "p20_int_ho_craft", "category": "interacting_rules", "split": "holdout",
        "kind": "int_craft", "labels": ["gather_wood", "gather_stone", "craft_tool", "build"],
        "initial": (0, 0, False, False), "observe_n": 4,
    },
    {
        "id": "p20_int_ho_climate", "category": "interacting_rules", "split": "holdout",
        "kind": "int_climate", "labels": ["heat", "cool", "toggle_heater", "toggle_cooler", "vent"],
        "initial": (2, False, False, False), "observe_n": 4,
    },
    {
        "id": "p20_int_ho_stages", "category": "interacting_rules", "split": "holdout",
        "kind": "int_stages", "labels": ["collect", "charge", "enable_power", "open_door", "reset"],
        "initial": (0, False, False, False, 0), "observe_n": 5,
    },
]


def _step(kind: str, s: Tuple[Any, ...], a: str, p: Dict[str, Any]) -> Tuple[Tuple[Any, ...], bool]:
    # Familiar
    if kind == "fam_counter":
        c, flag = s
        if a == "inc":
            if c < 3:
                return (c + 1, flag), True
            return s, False
        if a == "toggle":
            return (c, not flag), True
        if a == "reset":
            return (0, False), True
        return s, False
    if kind == "fam_door":
        key, unlocked, opened = s
        if a == "pick":
            if not key:
                return (True, unlocked, opened), True
            return s, False
        if a == "unlock":
            if key and not unlocked:
                return (key, True, opened), True
            return s, False
        if a == "open":
            if unlocked and not opened:
                return (key, unlocked, True), True
            return s, False
        if a == "close":
            if opened:
                return (key, unlocked, False), True
            return s, False
        return s, False
    if kind == "fam_switch":
        sw, light = s
        if a == "toggle":
            return (sw, not light), True
        if a == "enable":
            if not sw:
                return (True, light), True
            return s, False
        if a == "disable":
            if sw:
                return (False, light), True
            return s, False
        return s, False
    if kind == "fam_energy":
        energy, active = s
        if a == "charge":
            if energy < 4:
                return (energy + 1, active), True
            return s, False
        if a == "use":
            if energy >= 2:
                return (energy - 2, active), True
            return s, False
        if a == "activate":
            if not active and energy > 0:
                return (energy, True), True
            return s, False
        if a == "deactivate":
            if active:
                return (energy, False), True
            return s, False
        return s, False
    if kind == "fam_latch":
        aa, bb, count = s
        if a == "set_a":
            if not aa:
                return (True, bb, count + 1), True
            return s, False
        if a == "set_b":
            if aa and not bb:
                return (aa, True, count + 1), True
            return s, False
        if a == "clear":
            return (False, False, 0), True
        return s, False
    if kind == "fam_grid":
        x, y, on = s
        if a == "inc_x":
            if x < 5:
                return (x + 1, y, on), True
            return s, False
        if a == "inc_y":
            if y < 5:
                return (x, y + 1, on), True
            return s, False
        if a == "flip":
            return (x, y, not on), True
        if a == "zero":
            if on:
                return (0, 0, False), True
            return s, False
        return s, False

    # Unfamiliar mechanisms
    if kind == "unf_mod":
        x, y = s
        if a == "advance":
            return ((x + 1) % 3, (y + 1) % 3), True
        if a == "swap":
            return (y, x), True
        if a == "reset":
            if x != y:
                return (0, 0), True
            return s, False
        return s, False
    if kind == "unf_coupled":
        x, y, z = s
        if a == "step":
            nx = (x + 1) % 4
            ny = y + (1 if nx % 2 == 0 else -1)
            return (nx, ny, nx + ny), True
        if a == "couple":
            if x == y:
                return (x, y, z + x * y), True
            return s, False
        if a == "reset":
            if z > 5:
                return (1, 2, 3), True
            return s, False
        return s, False
    if kind == "unf_square":
        x, y = s
        if a == "square":
            if x < 4:
                return (x + 1, x * x), True
            return s, False
        if a == "add":
            return (x, y + x), True
        if a == "reset":
            if x >= 1:
                return (1, 0), True
            return s, False
        return s, False
    if kind == "unf_entity":
        ex0, ex1, w0, w1, total = s
        if a == "create0":
            if ex0 == 0:
                return (1, ex1, w0, w1, total + 1), True
            return s, False
        if a == "create1":
            if ex1 == 0:
                return (ex0, 1, w0, w1, total + 1), True
            return s, False
        if a == "grant0":
            if ex0 == 1 and w0 == 0:
                return (ex0, ex1, 1, w1, total), True
            return s, False
        if a == "grant1":
            if ex1 == 1 and w1 == 0:
                return (ex0, ex1, w0, 1, total), True
            return s, False
        if a == "write0":
            if ex0 == 1 and w0 == 1 and ex1 == 0:
                return (ex0, ex1, w0, w1, total + 1), True
            return s, False
        if a == "write1":
            if ex1 == 1 and w1 == 1 and ex0 == 0:
                return (ex0, ex1, w0, w1, total + 1), True
            return s, False
        return s, False
    if kind == "unf_threshold":
        level, alarm, latched = s
        if a == "bump":
            nl = min(5, level + 1)
            na = bool(alarm or nl >= 3)
            return (nl, na, latched), True
        if a == "drop":
            nl = max(0, level - 1)
            na = bool(alarm and nl >= 3)
            return (nl, na, latched), True
        if a == "ack":
            if alarm and not latched:
                return (level, False, True), True
            return s, False
        if a == "reset":
            return (0, False, False), True
        return s, False
    if kind == "unf_unique":
        s0, s1, s2 = s
        slots = [s0, s1, s2]
        idmap = {"put_a": 1, "put_b": 2, "put_c": 3}
        if a in idmap:
            val = idmap[a]
            if val in slots:
                return s, False
            for i in range(3):
                if slots[i] == 0:
                    slots[i] = val
                    return tuple(slots), True
            return s, False
        if a == "clear":
            if any(slots):
                return (0, 0, 0), True
            return s, False
        return s, False

    # Hidden latent state (full state includes hidden suffix; adapter observes prefix)
    if kind == "hid_counter":
        v, h = s
        if a == "inc":
            return (v + 1, h + 1), True
        if a == "claim":
            if v > 0:
                return (v + (1 if h >= 3 else 0), 0), True
            return s, False
        if a == "reset":
            return (0, 0), True
        return s, False
    if kind == "hid_gate":
        x, g = s
        if a == "press":
            if g and x < 5:
                return (x + 1, g), True
            return s, False
        if a == "pulse":
            return (x, not g), True
        if a == "reset":
            return (0, False), True
        return s, False
    if kind == "hid_mode":
        val, mode = s
        if a == "step":
            delta = 1 if mode == 0 else (-1 if mode == 1 else 2)
            nv = val + delta
            if nv < 0:
                nv = 0
            if nv > 5:
                nv = 5
            return (nv, mode), True
        if a == "switch":
            return (val, (mode + 1) % 3), True
        if a == "reset":
            return (0, 0), True
        return s, False
    if kind == "hid_resource":
        level, energy = s
        if a == "work":
            if energy > 0:
                return (level + 1, energy - 1), True
            return s, False
        if a == "rest":
            return (level, min(3, energy + 2)), True
        if a == "reset":
            return (0, 2), True
        return s, False
    if kind == "hid_delay":
        signal, pending, timer = s
        if a == "send":
            if not pending:
                return (signal, 1, 2), True
            return s, False
        if a == "tick":
            if timer > 0:
                nt = timer - 1
                if nt == 0:
                    return (1, 0, 0), True
                return (signal, pending, nt), True
            return s, False
        if a == "clear":
            return (0, 0, 0), True
        return s, False
    if kind == "hid_parity":
        score, parity = s
        if a == "gain":
            return (score + 1, 1 - parity), True
        if a == "bonus":
            if parity == 1:
                return (score + 2, 0), True
            return s, False
        if a == "reset":
            return (0, 0), True
        return s, False

    # Interacting rules
    if kind == "int_lock":
        key, unlocked, opened = s
        if a == "get_key":
            if not key:
                return (True, unlocked, opened), True
            return s, False
        if a == "unlock":
            if key and not unlocked:
                return (key, True, opened), True
            return s, False
        if a == "open":
            if unlocked and not opened:
                return (key, unlocked, True), True
            return s, False
        if a == "close":
            if opened:
                return (key, unlocked, False), True
            return s, False
        if a == "drop":
            if key:
                return (False, False, False), True
            return s, False
        return s, False
    if kind == "int_produce":
        energy, ore, ingot, on = s
        if a == "charge":
            if energy < 4:
                return (energy + 1, ore, ingot, on), True
            return s, False
        if a == "power":
            if not on and energy > 0:
                return (energy - 1, ore, ingot, True), True
            return s, False
        if a == "mine":
            if on and energy > 0:
                return (energy - 1, ore + 1, ingot, on), True
            return s, False
        if a == "smelt":
            if on and ore > 0:
                return (energy, ore - 1, ingot + 1, on), True
            return s, False
        return s, False
    if kind == "int_gears":
        x, y, z, ready = s
        if a == "prime":
            if not ready:
                return (x + 1, y, z, True), True
            return s, False
        if a == "turn":
            if ready:
                return (x + 1, y + x + 1, z, True), True
            return s, False
        if a == "engage":
            if ready and y >= 2:
                return (x, y, z + y, False), True
            return s, False
        if a == "reset":
            return (0, 0, 0, False), True
        return s, False
    if kind == "int_craft":
        wood, stone, tool, house = s
        if a == "gather_wood":
            if wood < 5:
                return (wood + 1, stone, tool, house), True
            return s, False
        if a == "gather_stone":
            if stone < 5:
                return (wood, stone + 1, tool, house), True
            return s, False
        if a == "craft_tool":
            if not tool and wood >= 2 and stone >= 1:
                return (wood - 2, stone - 1, True, house), True
            return s, False
        if a == "build":
            if tool and not house and wood >= 1:
                return (wood - 1, stone, tool, True), True
            return s, False
        return s, False
    if kind == "int_climate":
        temp, heater, cooler, alarm = s
        if a == "heat":
            if heater and temp < 6:
                return (temp + 1, heater, cooler, temp + 1 >= 5), True
            return s, False
        if a == "cool":
            if cooler and temp > 0:
                return (temp - 1, heater, cooler, temp - 1 >= 5), True
            return s, False
        if a == "toggle_heater":
            return (temp, not heater, False, alarm), True
        if a == "toggle_cooler":
            return (temp, False, not cooler, alarm), True
        if a == "vent":
            if temp > 0:
                return (temp - 1, heater, cooler, False), True
            return s, False
        return s, False
    if kind == "int_stages":
        tokens, keycard, power, opened, level = s
        if a == "collect":
            if tokens < 3:
                return (tokens + 1, keycard, power, opened, level), True
            return s, False
        if a == "charge":
            if tokens > 0 and not keycard:
                return (tokens - 1, True, power, opened, level), True
            return s, False
        if a == "enable_power":
            if not power and tokens >= 1:
                return (tokens - 1, keycard, True, opened, level), True
            return s, False
        if a == "open_door":
            if keycard and power and not opened:
                return (tokens, keycard, power, True, level + 1), True
            return s, False
        if a == "reset":
            return (0, False, False, False, 0), True
        return s, False
    raise ValueError(f"unknown benchmark kind: {kind}")


def _reward(kind: str, s: Tuple[Any, ...]) -> int:
    if kind == "fam_counter":
        return 1 if s[0] == 3 else 0
    if kind == "fam_door":
        return 1 if s[2] else 0
    if kind == "fam_switch":
        return 1 if (s[0] and s[1]) else 0
    if kind == "fam_energy":
        return 1 if s[1] else 0
    if kind == "fam_latch":
        return 1 if (s[0] and s[1]) else 0
    if kind == "fam_grid":
        return 1 if (s[0] >= 3 and s[1] >= 3) else 0
    if kind == "unf_mod":
        return 1 if s[0] == 2 else 0
    if kind == "unf_coupled":
        return 1 if s[2] >= 8 else 0
    if kind == "unf_square":
        return 1 if s[1] >= 9 else 0
    if kind == "unf_entity":
        return 1 if s[4] >= 2 else 0
    if kind == "unf_threshold":
        return 1 if s[1] else 0
    if kind == "unf_unique":
        return 1 if sum(1 for x in s[:3] if x != 0) >= 2 else 0
    if kind == "hid_counter":
        return 1 if s[0] >= 5 else 0
    if kind == "hid_gate":
        return 1 if s[0] >= 3 else 0
    if kind == "hid_mode":
        return 1 if s[0] >= 3 else 0
    if kind == "hid_resource":
        return 1 if s[0] >= 3 else 0
    if kind == "hid_delay":
        return 1 if s[0] == 1 else 0
    if kind == "hid_parity":
        return 1 if s[0] >= 4 else 0
    if kind == "int_lock":
        return 1 if s[2] else 0
    if kind == "int_produce":
        return 1 if s[2] >= 2 else 0
    if kind == "int_gears":
        return 1 if s[2] >= 4 else 0
    if kind == "int_craft":
        return 1 if s[3] else 0
    if kind == "int_climate":
        return 1 if s[3] else 0
    if kind == "int_stages":
        return 1 if (s[3] and s[4] >= 1) else 0
    return 0


class BenchmarkWorld(GenericEnvironment):
    capabilities = {
        "inspect": True, "observe": True, "execute": True,
        "reset": True, "snapshot": True, "restore": True,
    }

    def __init__(self, spec: Dict[str, Any]):
        self.spec = spec
        self.kind = spec["kind"]
        self._labels = list(spec["labels"])
        self._initial = tuple(spec["initial"])
        self._observe_n = int(spec.get("observe_n", len(self._initial)))
        self._params = dict(spec.get("params", {}))

    def initial(self):
        return self._initial

    def labels(self):
        return list(self._labels)

    def try_step(self, state, label):
        return _step(self.kind, tuple(state), label, self._params)

    def reward(self, state):
        return _reward(self.kind, tuple(state))

    def terminated(self, state):
        return False

    def invariants(self, state):
        return ()

    def observe_state(self, state):
        return tuple(state[: self._observe_n])

    def metadata(self):
        return {"capabilities": dict(self.capabilities), "n_labels": len(self._labels)}


class ObservedAdapter:
    """Phase17 Explorer-compatible adapter exposing only observed state.

    Snapshot/restore includes the full internal state so exploration is fair for
    hidden-state worlds; execute() returns only the observation.
    """

    def __init__(self, world: BenchmarkWorld):
        self.world = world
        self.counters = Counters()
        self._full = world.initial()
        self._state = tuple(world.observe_state(self._full))
        self.log: List[Dict[str, Any]] = []
        self.sequence = 0

    def capabilities(self) -> Dict[str, bool]:
        self.counters.metadata_queries += 1
        return dict(self.world.capabilities)

    def inspect(self) -> Dict[str, Any]:
        self.counters.inspections += 1
        return {
            "mode": "black-box",
            "actions": self.available_actions(),
            "capabilities": dict(self.world.capabilities),
        }

    def reset(self):
        self.counters.resets += 1
        self._full = self.world.initial()
        self._state = tuple(self.world.observe_state(self._full))
        return self.observe()

    def observe(self):
        self.counters.observations += 1
        self._state = tuple(self.world.observe_state(self._full))
        return self._state

    def available_actions(self) -> List[str]:
        self.counters.metadata_queries += 1
        return list(self.world.labels())

    def execute(self, action: str) -> Outcome:
        self.counters.actions += 1
        self.sequence += 1
        before = self._full
        ns, ok = self.world.try_step(self._full, action)
        if ok:
            self._full = tuple(ns)
        self._state = tuple(self.world.observe_state(self._full))
        out = Outcome(
            state=self._state,
            accepted=bool(ok),
            reward=self.world.reward(self._full),
            terminated=bool(self.world.terminated(self._full)),
            invariants=tuple(bool(x) for x in self.world.invariants(self._full)),
        )
        self.log.append({
            "seq": self.sequence,
            "action": action,
            "before": list(self._state),
            "after": list(out.state),
            "accepted": out.accepted,
        })
        return out

    def snapshot(self):
        self.counters.snapshots += 1
        return copy.deepcopy(self._full)

    def restore(self, snap):
        self.counters.restores += 1
        self._full = copy.deepcopy(snap)
        self._state = tuple(self.world.observe_state(self._full))

    def state(self):
        return tuple(self._state)


def get_spec(env_id: str) -> Dict[str, Any]:
    for spec in ENV_SPECS:
        if spec["id"] == env_id:
            return dict(spec)
    raise KeyError(env_id)


def make_world(env_id: str) -> BenchmarkWorld:
    return BenchmarkWorld(get_spec(env_id))


def manifest() -> Dict[str, Any]:
    return {
        "benchmark": "phase20_adversarial_world_construction",
        "environments": [
            {
                "id": s["id"],
                "category": s["category"],
                "split": s["split"],
                "n_actions": len(s["labels"]),
                "n_observed": s.get("observe_n", len(s["initial"])),
                "n_full": len(s["initial"]),
            }
            for s in ENV_SPECS
        ],
    }
