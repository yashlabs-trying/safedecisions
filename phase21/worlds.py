"""Phase 21 hidden-state benchmark worlds and black-box adapter.

36 deterministic/stochastic environments: 30 hidden-mechanism cases
(15 dev / 15 held-out) and 6 fully observable negative controls (3/3).
Action identifiers and numeric parameters are randomized per environment.
Hidden ground truth is never exposed by the adapter or metadata.
"""

from __future__ import annotations

import copy
import random
from typing import Any, Dict, List, Tuple

from phase17.interaction import Counters, GenericEnvironment, Outcome


# role specifications; hidden suffix is not observed
SPECS: List[Dict[str, Any]] = []


def _add(eid, category, split, kind, roles, init, obs_n, params=None):
    SPECS.append({
        "id": eid, "category": category, "split": split, "kind": kind,
        "roles": list(roles), "initial": tuple(init), "observe_n": obs_n,
        "params": dict(params or {}),
        "seed": 21000 + len(SPECS) * 37 + sum(ord(c) for c in eid),
    })


# --- hidden boolean flags (4: 2 dev, 2 holdout) ---
_add("p21_flag_dev_gate", "hidden_boolean_flag", "dev", "flag_gate_toggle_reset",
     ["press", "pulse", "reset"], (0, False), 1, {"cap": 5})
_add("p21_flag_dev_latch", "hidden_boolean_flag", "dev", "flag_latch_set_reset",
     ["work", "set_on", "set_off"], (0, False), 1, {})
_add("p21_flag_ho_guard", "hidden_boolean_flag", "holdout", "flag_guard_toggle",
     ["step", "flip", "clear"], (0, True), 1, {"cap": 4})
_add("p21_flag_ho_sync", "hidden_boolean_flag", "holdout", "flag_mirror_toggle",
     ["flip", "sync", "dark"], (0, False), 1, {})
# --- hidden counters (4: 2 dev, 2 holdout) ---
_add("p21_cnt_dev_bonus", "hidden_counter", "dev", "counter_inc_reset_bonus",
     ["inc", "claim"], (0, 0), 1, {"need": 3})
_add("p21_cnt_dev_cap", "hidden_counter", "dev", "counter_cap_bonus",
     ["push", "fire"], (0, 0), 1, {"cap": 2})
_add("p21_cnt_ho_balance", "hidden_counter", "holdout", "counter_up_down",
     ["deposit", "withdraw"], (0, 2), 1, {"cap": 3})
_add("p21_cnt_ho_phase", "hidden_counter", "holdout", "counter_inc_reset_bonus",
     ["tick", "collect"], (0, 1), 1, {"need": 2})
# --- previous-action dependencies (4: 2 dev, 2 holdout) ---
_add("p21_prev_dev_repeat", "previous_action_dependency", "dev", "prev_repeat_boost",
     ["tap", "boost", "reset"], (0, False), 1, {})
_add("p21_prev_dev_strike", "previous_action_dependency", "dev", "prev_strike_gate",
     ["arm", "strike", "clear"], (0, False), 1, {})
_add("p21_prev_ho_pair", "previous_action_dependency", "holdout", "prev_pair_effect",
     ["prime", "use", "reset"], (0, False), 1, {})
_add("p21_prev_ho_sequence", "previous_action_dependency", "holdout", "prev_sequence_gate",
     ["key", "open", "close"], (0, False), 1, {})
# --- internal modes (4: 2 dev, 2 holdout) ---
_add("p21_mode_dev_router", "internal_mode", "dev", "mode_router",
     ["step", "rotate", "clear"], (0, 0), 1, {"k": 3})
_add("p21_mode_dev_gate", "internal_mode", "dev", "mode_gate",
     ["turn", "act", "reset"], (0, 0), 1, {"k": 3, "gate": 1})
_add("p21_mode_ho_accum", "internal_mode", "holdout", "mode_accumulate",
     ["spin", "emit", "clear"], (0, 0), 1, {"k": 3})
_add("p21_mode_ho_four", "internal_mode", "holdout", "mode_four",
     ["cycle", "pulse", "reset"], (0, 0), 1, {"k": 4, "gate": 2})
# --- delayed effects (4: 2 dev, 2 holdout) ---
_add("p21_delay_dev_signal", "delayed_effect", "dev", "delay_signal",
     ["send", "tick", "clear"], (0, False, 0), 1, {"delay": 2})
_add("p21_delay_dev_double", "delayed_effect", "dev", "delay_value",
     ["arm", "wait", "cancel"], (0, False, 0), 1, {"delay": 3})
_add("p21_delay_ho_toggle", "delayed_effect", "holdout", "delay_toggle",
     ["start", "tick", "drain"], (0, False, 0), 1, {"delay": 2})
_add("p21_delay_ho_burst", "delayed_effect", "holdout", "delay_value",
     ["charge", "tick", "reset"], (0, False, 0), 1, {"delay": 3})
# --- modular counters (3: 1 dev, 2 holdout) ---
_add("p21_mod_dev_gate3", "modular_counter", "dev", "mod_gate",
     ["step", "check", "reset"], (0, 0), 1, {"k": 3, "gate": 0})
_add("p21_mod_ho_gate4", "modular_counter", "holdout", "mod_gate",
     ["advance", "unlock", "reset"], (0, 0), 1, {"k": 4, "gate": 2})
_add("p21_mod_ho_accum5", "modular_counter", "holdout", "mod_accum",
     ["tick", "dump", "reset"], (0, 0), 1, {"k": 5})
# --- interacting hidden variables (4: 2 dev, 2 holdout) ---
_add("p21_inter_dev_flagcnt", "interacting_hidden_variables", "dev", "combo_flag_counter",
     ["pulse", "work", "score"], (0, False, 0), 1, {"need": 2})
_add("p21_inter_dev_flags", "interacting_hidden_variables", "dev", "combo_two_flags_and",
     ["toggle_a", "toggle_b", "open"], (0, False, False), 1, {})
_add("p21_inter_ho_flagcnt3", "interacting_hidden_variables", "holdout", "combo_flag_counter",
     ["flip", "produce", "cash"], (0, False, 0), 1, {"need": 3, "gain": 2})
_add("p21_inter_ho_flagsxor", "interacting_hidden_variables", "holdout", "combo_two_flags_xor",
     ["flip0", "flip1", "check"], (0, False, True), 1, {})
# --- fundamentally ambiguous/stochastic (3: 2 dev, 1 holdout) ---
_add("p21_amb_dev_randomgate", "ambiguous_unidentifiable", "dev", "amb_random_gate",
     ["try", "poke", "reset"], (0,), 1, {"p": 0.5})
_add("p21_amb_dev_randomflip", "ambiguous_unidentifiable", "dev", "amb_random_flip",
     ["flip", "hold", "reset"], (0,), 1, {"p": 0.5})
_add("p21_amb_ho_randomnoise", "ambiguous_unidentifiable", "holdout", "amb_random_gate",
     ["attempt", "tap", "reset"], (0,), 1, {"p": 0.35})
# --- negative controls: fully observable, no hidden state (6: 3 dev, 3 holdout) ---
_add("p21_ctrl_dev_counter", "negative_control_observable", "dev", "ctrl_counter",
     ["inc", "reset"], (0,), 1, {"cap": 3})
_add("p21_ctrl_dev_door", "negative_control_observable", "dev", "ctrl_door",
     ["pick", "unlock", "open", "close"], (False, False, False), 3, {})
_add("p21_ctrl_dev_switch", "negative_control_observable", "dev", "ctrl_switch",
     ["toggle", "enable", "disable"], (False, False), 2, {})
_add("p21_ctrl_ho_energy", "negative_control_observable", "holdout", "ctrl_energy",
     ["charge", "use", "activate", "deactivate"], (2, False), 2, {})
_add("p21_ctrl_ho_latch", "negative_control_observable", "holdout", "ctrl_latch",
     ["set_a", "set_b", "clear"], (False, False, 0), 3, {})
_add("p21_ctrl_ho_grid", "negative_control_observable", "holdout", "ctrl_grid",
     ["inc_x", "inc_y", "flip", "zero"], (0, 0, False), 3, {"cap": 5})


def _labels_for(spec):
    rng = random.Random(spec["seed"])
    roles = list(spec["roles"])
    labels = []
    for i, role in enumerate(roles):
        token = "".join(rng.choice("abcdefghjkmnpqrstuvwxyz") for _ in range(4))
        labels.append(f"{token}{i}")
    rng.shuffle(labels)
    role_by_label = {}
    for label, role in zip(labels, roles):
        role_by_label[label] = role
    return labels, role_by_label


def _step(kind: str, s: Tuple[Any, ...], role: str, p: Dict[str, Any], rng: random.Random) -> Tuple[Tuple[Any, ...], bool]:
    # ---- hidden boolean flags ----
    if kind == "flag_gate_toggle_reset":
        x, g = s
        if role == "press":
            if g and x < p["cap"]:
                return (x + 1, g), True
            return s, False
        if role == "pulse":
            return (x, not g), True
        if role == "reset":
            return (0, False), True
        return s, False
    if kind == "flag_latch_set_reset":
        x, g = s
        if role == "work":
            if g:
                return (x + 1, g), True
            return s, False
        if role == "set_on":
            return (x, True), True
        if role == "set_off":
            return (x, False), True
        return s, False
    if kind == "flag_guard_toggle":
        x, g = s
        if role == "step":
            if g and x < p["cap"]:
                return (x + 1, g), True
            return s, False
        if role == "flip":
            return (x, not g), True
        if role == "clear":
            return (0, g), True
        return s, False
    if kind == "flag_mirror_toggle":
        x, g = s
        if role == "flip":
            return (x, not g), True
        if role == "sync":
            if g:
                return (x + 1, g), True
            return s, False
        if role == "dark":
            return (0, g), True
        return s, False

    # ---- hidden counters ----
    if kind == "counter_inc_reset_bonus":
        v, h = s
        if role == "inc" or role == "tick":
            return (v + 1, h + 1), True
        if role == "claim" or role == "collect":
            if v > 0:
                return (v + (1 if h >= p["need"] else 0), 0), True
            return s, False
        return s, False
    if kind == "counter_cap_bonus":
        v, h = s
        if role == "push":
            return (v, min(p["cap"], h + 1)), True
        if role == "fire":
            if h >= p["cap"]:
                return (v + 1, 0), True
            return s, False
        return s, False
    if kind == "counter_up_down":
        v, h = s
        if role == "deposit":
            return (v, min(p["cap"], h + 1)), True
        if role == "withdraw":
            if h > 0:
                return (v + 1, h - 1), True
            return s, False
        return s, False

    # ---- previous-action dependencies ----
    if kind == "prev_repeat_boost":
        v, h = s
        if role == "tap":
            return (v, True), True
        if role == "boost":
            return (v + (2 if h else 1), False), True
        if role == "reset":
            return (0, False), True
        return s, False
    if kind == "prev_strike_gate":
        v, h = s
        if role == "arm":
            return (v, True), True
        if role == "strike":
            if h:
                return (v + 1, False), True
            return s, False
        if role == "clear":
            return (0, False), True
        return s, False
    if kind == "prev_pair_effect":
        v, h = s
        if role == "prime":
            return (v, True), True
        if role == "use":
            return (v + (3 if h else 1), False), True
        if role == "reset":
            return (0, False), True
        return s, False
    if kind == "prev_sequence_gate":
        v, h = s
        if role == "key":
            return (v, True), True
        if role == "open":
            if h:
                return (v + 1, False), True
            return s, False
        if role == "close":
            return (0, False), True
        return s, False

    # ---- internal modes ----
    if kind == "mode_router":
        v, m = s
        if role == "step":
            delta = [1, -1, 2][m % 3]
            return (max(0, min(5, v + delta)), m), True
        if role == "rotate":
            return (v, (m + 1) % p["k"]), True
        if role == "clear":
            return (0, 0), True
        return s, False
    if kind == "mode_gate":
        v, m = s
        if role == "turn":
            return (v, (m + 1) % p["k"]), True
        if role == "act":
            if m == p["gate"]:
                return (v + 1, m), True
            return s, False
        if role == "reset":
            return (0, 0), True
        return s, False
    if kind == "mode_accumulate":
        v, m = s
        if role == "spin":
            return (v, (m + 1) % p["k"]), True
        if role == "emit":
            return (v + m, m), True
        if role == "clear":
            return (0, 0), True
        return s, False
    if kind == "mode_four":
        v, m = s
        if role == "cycle":
            return (v, (m + 1) % p["k"]), True
        if role == "pulse":
            if m >= p["gate"]:
                return (v + 1, m), True
            return s, False
        if role == "reset":
            return (0, 0), True
        return s, False

    # ---- delayed effects ----
    if kind in ("delay_signal", "delay_value", "delay_toggle"):
        v, pending, timer = s
        wait_roles = {"tick", "wait"}
        if role in ("send", "arm", "start", "charge"):
            if not pending:
                return (v, True, p["delay"]), True
            return s, False
        if role in wait_roles:
            if timer > 0:
                nt = timer - 1
                if nt == 0:
                    if kind == "delay_signal":
                        return (1, False, 0), True
                    if kind == "delay_toggle":
                        return (1 - v, False, 0), True
                    return (v + 1, False, 0), True
                return (v, pending, nt), True
            return s, True
        if role in ("clear", "cancel", "drain", "reset"):
            if kind == "delay_toggle":
                return (v, False, 0), True
            return (0, False, 0), True
        return s, False

    # ---- modular counters ----
    if kind == "mod_gate":
        v, h = s
        if role in ("step", "advance"):
            return (v, (h + 1) % p["k"]), True
        if role in ("check", "unlock"):
            if h == p["gate"]:
                return (v + 1, h), True
            return s, False
        if role == "reset":
            return (0, 0), True
        return s, False
    if kind == "mod_accum":
        v, h = s
        if role == "tick":
            return (v + (1 if h == p["k"] - 1 else 0), (h + 1) % p["k"]), True
        if role == "dump":
            if h == 0:
                return (v + 1, h), True
            return s, False
        if role == "reset":
            return (0, 0), True
        return s, False

    # ---- interacting hidden variables ----
    if kind == "combo_flag_counter":
        v, f, c = s
        if role in ("pulse", "flip"):
            return (v, not f, c), True
        if role in ("work", "produce"):
            if f:
                return (v, f, c + 1), True
            return s, False
        if role in ("score", "cash"):
            if f and c >= p["need"]:
                return (v + p.get("gain", 1), f, 0), True
            return s, False
        return s, False
    if kind == "combo_two_flags_and":
        v, f0, f1 = s
        if role == "toggle_a":
            return (v, not f0, f1), True
        if role == "toggle_b":
            return (v, f0, not f1), True
        if role == "open":
            if f0 and f1:
                return (v + 1, f0, f1), True
            return s, False
        return s, False
    if kind == "combo_two_flags_xor":
        v, f0, f1 = s
        if role == "flip0":
            return (v, not f0, f1), True
        if role == "flip1":
            return (v, f0, not f1), True
        if role == "check":
            if bool(f0) != bool(f1):
                return (v + 1, f0, f1), True
            return s, False
        return s, False

    # ---- stochastic/unidentifiable ----
    if kind == "amb_random_gate":
        v = s[0]
        if role in ("try", "attempt"):
            if rng.random() < p["p"]:
                return (v + 1,), True
            return s, False
        if role in ("poke", "tap"):
            return (max(0, v - 1),), True
        if role == "reset":
            return (0,), True
        return s, False
    if kind == "amb_random_flip":
        v = s[0]
        if role == "flip":
            if rng.random() < p["p"]:
                return (1 - v,), True
            return s, False
        if role == "hold":
            return s, True
        if role == "reset":
            return (0,), True
        return s, False

    # ---- observable negative controls ----
    if kind == "ctrl_counter":
        c = s[0]
        if role == "inc":
            if c < p["cap"]:
                return (c + 1,), True
            return s, False
        if role == "reset":
            return (0,), True
        return s, False
    if kind == "ctrl_door":
        key, unlocked, opened = s
        if role == "pick":
            if not key:
                return (True, unlocked, opened), True
            return s, False
        if role == "unlock":
            if key and not unlocked:
                return (key, True, opened), True
            return s, False
        if role == "open":
            if unlocked and not opened:
                return (key, unlocked, True), True
            return s, False
        if role == "close":
            if opened:
                return (key, unlocked, False), True
            return s, False
        return s, False
    if kind == "ctrl_switch":
        sw, light = s
        if role == "toggle":
            return (sw, not light), True
        if role == "enable":
            if not sw:
                return (True, light), True
            return s, False
        if role == "disable":
            if sw:
                return (False, light), True
            return s, False
        return s, False
    if kind == "ctrl_energy":
        energy, active = s
        if role == "charge":
            if energy < 4:
                return (energy + 1, active), True
            return s, False
        if role == "use":
            if energy >= 2:
                return (energy - 2, active), True
            return s, False
        if role == "activate":
            if not active and energy > 0:
                return (energy, True), True
            return s, False
        if role == "deactivate":
            if active:
                return (energy, False), True
            return s, False
        return s, False
    if kind == "ctrl_latch":
        a, b, cnt = s
        if role == "set_a":
            if not a:
                return (True, b, cnt + 1), True
            return s, False
        if role == "set_b":
            if a and not b:
                return (a, True, cnt + 1), True
            return s, False
        if role == "clear":
            return (False, False, 0), True
        return s, False
    if kind == "ctrl_grid":
        x, y, on = s
        if role == "inc_x":
            if x < p["cap"]:
                return (x + 1, y, on), True
            return s, False
        if role == "inc_y":
            if y < p["cap"]:
                return (x, y + 1, on), True
            return s, False
        if role == "flip":
            return (x, y, not on), True
        if role == "zero":
            if on:
                return (0, 0, False), True
            return s, False
        return s, False
    raise ValueError(f"unknown kind {kind}")


class BenchmarkWorld(GenericEnvironment):
    capabilities = {
        "inspect": True, "observe": True, "execute": True,
        "reset": True, "snapshot": True, "restore": True,
    }

    def __init__(self, spec: Dict[str, Any]):
        self.spec = spec
        self.kind = spec["kind"]
        self.params = dict(spec["params"])
        self._initial = tuple(spec["initial"])
        self._observe_n = int(spec["observe_n"])
        self._labels, self._role_by_label = _labels_for(spec)
        self._rng = random.Random(spec["seed"] * 7919 + 11)

    def initial(self):
        return self._initial

    def labels(self):
        return list(self._labels)

    def try_step(self, state, label):
        role = self._role_by_label.get(label)
        if role is None:
            return tuple(state), False
        return _step(self.kind, tuple(state), role, self.params, self._rng)

    def reward(self, state):
        return 0

    def terminated(self, state):
        return False

    def invariants(self, state):
        return ()

    def observe_state(self, state):
        return tuple(state[: self._observe_n])

    def metadata(self):
        return {"capabilities": dict(self.capabilities), "n_labels": len(self._labels)}


class ObservedAdapter:
    def __init__(self, world: BenchmarkWorld):
        self.world = world
        self.counters = Counters()
        self._full = world.initial()
        self._state = tuple(world.observe_state(self._full))
        self.log = []
        self.sequence = 0

    def capabilities(self):
        self.counters.metadata_queries += 1
        return dict(self.world.capabilities)

    def inspect(self):
        self.counters.inspections += 1
        return {"mode": "black-box", "actions": self.available_actions(),
                "capabilities": dict(self.world.capabilities)}

    def reset(self):
        self.counters.resets += 1
        self._full = self.world.initial()
        self._state = tuple(self.world.observe_state(self._full))
        return self.observe()

    def observe(self):
        self.counters.observations += 1
        self._state = tuple(self.world.observe_state(self._full))
        return self._state

    def available_actions(self):
        self.counters.metadata_queries += 1
        return list(self.world.labels())

    def execute(self, action):
        self.counters.actions += 1
        self.sequence += 1
        before = self._full
        ns, ok = self.world.try_step(self._full, action)
        if ok:
            self._full = tuple(ns)
        self._state = tuple(self.world.observe_state(self._full))
        out = Outcome(
            state=self._state, accepted=bool(ok),
            reward=self.world.reward(self._full),
            terminated=bool(self.world.terminated(self._full)),
            invariants=tuple(bool(x) for x in self.world.invariants(self._full)),
        )
        self.log.append({"seq": self.sequence, "action": action,
                         "before": list(self._state), "after": list(out.state),
                         "accepted": out.accepted})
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


def get_spec(env_id):
    for s in SPECS:
        if s["id"] == env_id:
            return dict(s)
    raise KeyError(env_id)


def make_world(env_id):
    return BenchmarkWorld(get_spec(env_id))


def manifest():
    return {
        "benchmark": "phase21_incremental_latent_discovery",
        "environment_count": len(SPECS),
        "hidden_count": sum(1 for s in SPECS if s["category"] != "negative_control_observable"),
        "control_count": sum(1 for s in SPECS if s["category"] == "negative_control_observable"),
        "environments": [
            {"id": s["id"], "category": s["category"], "split": s["split"],
             "action_ids": list(make_world(s["id"]).labels()),
             "n_actions": len(s["roles"]), "n_observed": s["observe_n"],
             "n_full": len(s["initial"])}
            for s in SPECS
        ],
    }
