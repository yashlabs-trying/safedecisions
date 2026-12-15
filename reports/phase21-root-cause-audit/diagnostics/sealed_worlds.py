"""Sealed Phase 21-Q benchmark: 32 independently implemented unseen environments.

Evaluator/ground truth is frozen before execution. Learner receives only the
black-box world interface (initial/labels/try_step/observe_state/reward/...);
no hidden specification, source, or truth trace is exposed.
"""
from __future__ import annotations
import copy, random
from phase17.interaction import Counters, GenericEnvironment, Outcome

SPECS = []
def add(eid, cat, split, kind, roles, init, obs_n, params=None):
    SPECS.append({"id": eid, "category": cat, "split": split, "kind": kind,
                  "roles": list(roles), "initial": tuple(init), "observe_n": obs_n,
                  "params": dict(params or {}), "seed": 31000 + len(SPECS) * 41 + sum(ord(c) for c in eid)})


def _step(kind, s, role, p, rng):
    # hidden counters
    if kind == "cnt_increset2":
        v, h = s
        if role == "add": return (v + 1, h + 1), True
        if role == "take":
            if v > 0: return (v + (1 if h >= 2 else 0), 0), True
            return s, False
        if role == "zero": return (0, 0), True
        return s, False
    if kind == "cnt_cap3":
        v, h = s
        if role == "push": return (v, min(3, h + 1)), True
        if role == "use":
            if h >= 3: return (v + 1, 0), True
            return s, False
        return s, False
    if kind == "cnt_updown4":
        v, h = s
        if role == "store": return (v, min(4, h + 1)), True
        if role == "spend":
            if h > 0: return (v + 1, h - 1), True
            return s, False
        return s, False
    if kind == "cnt_reset2":
        v, h = s
        if role == "bump": return (v + 1, h + 1), True
        if role == "flush":
            if v > 0: return (v + (1 if h >= 3 else 0), 2), True
            return s, False
        return s, False
    # hidden modes
    if kind == "mode_gate3":
        v, m = s
        if role == "rot": return (v, (m + 1) % 3), True
        if role == "fire":
            if m == 2: return (v + 1, m), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    if kind == "mode_gate5":
        v, m = s
        if role == "rot": return (v, (m + 1) % 5), True
        if role == "fire":
            if m == 3: return (v + 1, m), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    if kind == "mode_two_actions":
        v, m = s
        if role == "alpha": return (v, (m + 1) % 3 if m != 2 else 0), True
        if role == "beta": return (v, 1 if m == 0 else (2 if m == 1 else 1)), True
        if role == "probe":
            if m == 1: return (v + 1, m), True
            return s, False
        return s, False
    if kind == "mode_router_clamp":
        v, m = s
        if role == "cycle": return (v, (m + 1) % 3), True
        if role == "step":
            delta = [1, -1, 2][m]
            return (max(0, min(6, v + delta)), m), True
        if role == "clear": return (0, 0), True
        return s, False
    # delayed
    if kind in ("delay2_value", "delay3_toggle", "delay4_value", "delay3_resend"):
        v, pending, timer = s
        start_roles = {"arm", "start", "charge"}
        tick_roles = {"tick", "wait"}
        if role in start_roles:
            if role == "charge" and kind == "delay3_resend":
                return (v, True, p["delay"]), True
            if not pending: return (v, True, p["delay"]), True
            return s, False
        if role in tick_roles:
            if timer > 0:
                nt = timer - 1
                if nt == 0:
                    if kind == "delay3_toggle": return (1 - v, False, 0), True
                    return (v + 1, False, 0), True
                return (v, pending, nt), True
            return s, True
        if role in ("clear", "cancel", "drain", "reset"):
            if kind == "delay3_toggle": return (v, False, 0), True
            return (0, False, 0), True
        return s, False
    # modular
    if kind == "mod3_gate":
        v, h = s
        if role == "step": return (v, (h + 1) % 3), True
        if role == "check":
            if h == 1: return (v + 1, h), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    if kind == "mod4_check":
        v, h = s
        if role == "advance": return (v, (h + 1) % 4), True
        if role == "check":
            if h == 2: return (v + 1, h), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    if kind == "mod5_dump":
        v, h = s
        if role == "tick":
            return (v + (1 if h == 4 else 0), (h + 1) % 5), True
        if role == "dump":
            if h == 0: return (v + 1, h), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    if kind == "mod6_gate":
        v, h = s
        if role == "advance": return (v, (h + 1) % 6), True
        if role == "check":
            if h == 4: return (v + 1, h), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    # interacting
    if kind == "flag_counter2":
        v, f, c = s
        if role == "flip": return (v, not f, c), True
        if role == "work":
            if f: return (v, f, c + 1), True
            return s, False
        if role == "cash":
            if f and c >= 2: return (v + 1, f, 0), True
            return s, False
        return s, False
    if kind == "two_flags_and":
        v, f0, f1 = s
        if role == "a": return (v, not f0, f1), True
        if role == "b": return (v, f0, not f1), True
        if role == "open":
            if f0 and f1: return (v + 1, f0, f1), True
            return s, False
        return s, False
    if kind == "mode_counter_pair":
        v, m, c = s
        if role == "mode": return (v, (m + 1) % 2, c), True
        if role == "count": return (v, m, c + 1), True
        if role == "claim":
            if m == 1 and c >= 2: return (v + 1, m, 0), True
            return s, False
        return s, False
    if kind == "two_flags_separate":
        v, f0, f1 = s
        if role == "left": return (v + (1 if f0 else 0), not f0, f1), True
        if role == "right": return (v + (1 if f1 else 0), f0, not f1), True
        if role == "both":
            if f0 and f1: return (v + 2, f0, f1), True
            return s, False
        return s, False
    # observable familiar with unfamiliar params
    if kind == "fam_counter7":
        c = s[0]
        if role == "inc": return ((c + 1,), True) if c < 7 else (s, False)
        if role == "dec": return ((c - 1,), True) if c > 2 else (s, False)
        if role == "reset": return ((0,), True)
        return s, False
    if kind == "fam_resource":
        energy, active = s
        if role == "charge": return ((min(4, energy + 1), active), True)
        if role == "spend":
            if energy >= 2: return ((energy - 2, active), True)
            return s, False
        if role == "enable":
            if not active and energy > 0: return ((energy, True), True)
            return s, False
        if role == "disable":
            if active: return ((energy, False), True)
            return s, False
        return s, False
    if kind == "fam_lock":
        key, unl, opened = s
        if role == "pick": return ((True, unl, opened), True) if not key else (s, False)
        if role == "unlock": return ((key, True, opened), True) if key and not unl else (s, False)
        if role == "open": return ((key, unl, True), True) if unl and not opened else (s, False)
        if role == "close": return ((key, unl, False), True) if opened else (s, False)
        return s, False
    if kind == "fam_switch3":
        sw, light, extra = s
        if role == "toggle": return ((sw, not light, extra), True)
        if role == "enable": return ((True, light, extra), True) if not sw else (s, False)
        if role == "disable": return ((False, light, extra), True) if sw else (s, False)
        if role == "arm": return ((sw, light, True), True) if not extra else (s, False)
        return s, False
    # novel compositions
    if kind == "flag_delay_combo":
        v, f, pending, timer = s
        if role == "flip": return (v, not f, pending, timer), True
        if role == "arm":
            if f and not pending: return (v, f, True, 2), True
            return s, False
        if role == "tick":
            if timer > 0:
                nt = timer - 1
                if nt == 0: return (v + 1, f, False, 0), True
                return (v, f, pending, nt), True
            return s, True
        if role == "clear": return (0, False, False, 0), True
        return s, False
    if kind == "mode_flag_delay":
        # two-stage: mode 0/1 toggled by select, arm works only in mode 1, delay2 adds v
        v, m, pending, timer = s
        if role == "select": return (v, 1 - m, pending, timer), True
        if role == "arm":
            if m == 1 and not pending: return (v, m, True, 2), True
            return s, False
        if role == "tick":
            if timer > 0:
                nt = timer - 1
                if nt == 0: return (v + 2, m, False, 0), True
                return (v, m, pending, nt), True
            return s, True
        if role == "reset": return (0, 0, False, 0), True
        return s, False
    # rare exceptions
    if kind == "rare_visible_reset":
        v = s[0]
        if role == "inc":
            if v == 4: return ((0,), True)
            return ((v + 1,), True)
        if role == "reset": return ((0,), True)
        if role == "dec": return ((v - 1,), True) if v > 0 else (s, False)
        return s, False
    if kind == "rare_hidden_threshold":
        v, h = s
        if role == "tap": return (v, min(3, h + 1)), True
        if role == "fire":
            if h == 3: return (v + 1, 0), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    # ambiguous stochastic
    if kind == "amb_gate":
        v = s[0]
        if role == "try":
            if rng.random() < p["p"]: return ((v + 1,), True)
            return s, False
        if role == "poke": return ((max(0, v - 1),), True)
        if role == "reset": return ((0,), True)
        return s, False
    if kind == "amb_flip":
        v = s[0]
        if role == "flip":
            if rng.random() < p["p"]: return ((1 - v,), True)
            return s, False
        if role == "hold": return s, True
        if role == "reset": return ((0,), True)
        return s, False
    # simple observable negative controls
    if kind == "ctrl_counter":
        c = s[0]
        if role == "inc": return ((c + 1,), True) if c < 5 else (s, False)
        if role == "reset": return ((0,), True)
        return s, False
    if kind == "ctrl_door":
        key, unl, opened = s
        if role == "pick": return ((True, unl, opened), True) if not key else (s, False)
        if role == "unlock": return ((key, True, opened), True) if key and not unl else (s, False)
        if role == "open": return ((key, unl, True), True) if unl and not opened else (s, False)
        if role == "close": return ((key, unl, False), True) if opened else (s, False)
        return s, False
    raise ValueError(kind)


# 32 envs, 16 dev/16 holdout
add("s_cnt_dev_a", "sealed_hidden_counter", "dev", "cnt_increset2", ["add", "take", "zero"], (0, 0), 1)
add("s_cnt_dev_b", "sealed_hidden_counter", "dev", "cnt_cap3", ["push", "use"], (0, 0), 1)
add("s_cnt_ho_c", "sealed_hidden_counter", "holdout", "cnt_updown4", ["store", "spend"], (0, 2), 1)
add("s_cnt_ho_d", "sealed_hidden_counter", "holdout", "cnt_reset2", ["bump", "flush"], (0, 0), 1, {"note": "reset to nonzero"})
add("s_mode_dev_a", "sealed_hidden_mode", "dev", "mode_gate3", ["rot", "fire", "reset"], (0, 0), 1)
add("s_mode_dev_b", "sealed_hidden_mode", "dev", "mode_gate5", ["rot", "fire", "reset"], (0, 0), 1)
add("s_mode_ho_c", "sealed_hidden_mode", "holdout", "mode_two_actions", ["alpha", "beta", "probe"], (0, 0), 1, {"note": "two transition actions"})
add("s_mode_ho_d", "sealed_hidden_mode", "holdout", "mode_router_clamp", ["cycle", "step", "clear"], (0, 0), 1)
add("s_delay_dev_a", "sealed_delayed", "dev", "delay2_value", ["arm", "tick", "clear"], (0, False, 0), 1, {"delay": 2})
add("s_delay_dev_b", "sealed_delayed", "dev", "delay3_toggle", ["start", "tick", "drain"], (0, False, 0), 1, {"delay": 3})
add("s_delay_ho_c", "sealed_delayed", "holdout", "delay4_value", ["charge", "wait", "reset"], (0, False, 0), 1, {"delay": 4})
add("s_delay_ho_d", "sealed_delayed", "holdout", "delay3_resend", ["charge", "tick", "cancel"], (0, False, 0), 1, {"delay": 3})
add("s_mod_dev_a", "sealed_modular", "dev", "mod3_gate", ["step", "check", "reset"], (0, 0), 1)
add("s_mod_dev_b", "sealed_modular", "dev", "mod4_check", ["advance", "check", "reset"], (0, 0), 1)
add("s_mod_ho_c", "sealed_modular", "holdout", "mod5_dump", ["tick", "dump", "reset"], (0, 0), 1)
add("s_mod_ho_d", "sealed_modular", "holdout", "mod6_gate", ["advance", "check", "reset"], (0, 0), 1)
add("s_inter_dev_a", "sealed_interacting", "dev", "flag_counter2", ["flip", "work", "cash"], (0, False, 0), 1)
add("s_inter_dev_b", "sealed_interacting", "dev", "two_flags_and", ["a", "b", "open"], (0, False, False), 1)
add("s_inter_ho_c", "sealed_interacting", "holdout", "mode_counter_pair", ["mode", "count", "claim"], (0, 0, 0), 1, {"note": "mode+counter pair"})
add("s_inter_ho_d", "sealed_interacting", "holdout", "two_flags_separate", ["left", "right", "both"], (0, False, False), 1)
add("s_fam_dev_a", "sealed_familiar_params", "dev", "fam_counter7", ["inc", "dec", "reset"], (0,), 1)
add("s_fam_dev_b", "sealed_familiar_params", "dev", "fam_resource", ["charge", "spend", "enable", "disable"], (2, False), 2)
add("s_fam_ho_c", "sealed_familiar_params", "holdout", "fam_lock", ["pick", "unlock", "open", "close"], (False, False, False), 3)
add("s_fam_ho_d", "sealed_familiar_params", "holdout", "fam_switch3", ["toggle", "enable", "disable", "arm"], (False, False, False), 3)
add("s_comp_dev_a", "sealed_novel_composition", "dev", "flag_delay_combo", ["flip", "arm", "tick", "clear"], (0, False, False, 0), 1)
add("s_comp_ho_b", "sealed_novel_composition", "holdout", "mode_flag_delay", ["select", "arm", "tick", "reset"], (0, 0, False, 0), 1)
add("s_rare_dev_a", "sealed_rare_exception", "dev", "rare_visible_reset", ["inc", "dec", "reset"], (0,), 1)
add("s_rare_ho_b", "sealed_rare_exception", "holdout", "rare_hidden_threshold", ["tap", "fire", "reset"], (0, 0), 1)
add("s_amb_dev_a", "sealed_ambiguous", "dev", "amb_gate", ["try", "poke", "reset"], (0,), 1, {"p": 0.5})
add("s_amb_ho_b", "sealed_ambiguous", "holdout", "amb_flip", ["flip", "hold", "reset"], (0,), 1, {"p": 0.45})
add("s_ctrl_dev_a", "sealed_negative_control", "dev", "ctrl_counter", ["inc", "reset"], (0,), 1)
add("s_ctrl_ho_b", "sealed_negative_control", "holdout", "ctrl_door", ["pick", "unlock", "open", "close"], (False, False, False), 3)


class SealedWorld(GenericEnvironment):
    capabilities = {"inspect": True, "observe": True, "execute": True, "reset": True, "snapshot": True, "restore": True}
    def __init__(self, spec):
        self.spec = spec; self.kind = spec["kind"]; self.params = dict(spec["params"])
        self._initial = tuple(spec["initial"]); self._observe_n = spec["observe_n"]
        self._labels, self._role_by_label = _labels_for(spec)
        self._rng = random.Random(spec["seed"] * 7919 + 3)
    def initial(self): return self._initial
    def labels(self): return list(self._labels)
    def try_step(self, state, label):
        role = self._role_by_label.get(label)
        if role is None: return tuple(state), False
        return _step(self.kind, tuple(state), role, self.params, self._rng)
    def reward(self, state): return 0
    def terminated(self, state): return False
    def invariants(self, state): return ()
    def observe_state(self, state): return tuple(state[:self._observe_n])
    def metadata(self): return {"capabilities": dict(self.capabilities), "n_labels": len(self._labels)}


def _labels_for(spec):
    rng = random.Random(spec["seed"])
    roles = list(spec["roles"]); labels = []
    for i, role in enumerate(roles):
        token = "".join(rng.choice("abcdefghjkmnpqrstuvwxyz") for _ in range(4))
        labels.append(f"{token}{i}")
    rng.shuffle(labels)
    return labels, {lab: role for lab, role in zip(labels, roles)}


class SealedAdapter:
    def __init__(self, world):
        self.world = world; self.counters = Counters()
        self._full = world.initial(); self._state = tuple(world.observe_state(self._full))
        self.log = []; self.sequence = 0
    def capabilities(self): self.counters.metadata_queries += 1; return dict(self.world.capabilities)
    def inspect(self): self.counters.inspections += 1; return {"mode": "black-box", "actions": self.available_actions(), "capabilities": dict(self.world.capabilities)}
    def reset(self):
        self.counters.resets += 1; self._full = self.world.initial()
        self._state = tuple(self.world.observe_state(self._full)); return self.observe()
    def observe(self): self.counters.observations += 1; self._state = tuple(self.world.observe_state(self._full)); return self._state
    def available_actions(self): self.counters.metadata_queries += 1; return list(self.world.labels())
    def execute(self, action):
        self.counters.actions += 1; self.sequence += 1; before = self._full
        ns, ok = self.world.try_step(self._full, action)
        if ok: self._full = tuple(ns)
        self._state = tuple(self.world.observe_state(self._full))
        out = Outcome(state=self._state, accepted=bool(ok), reward=self.world.reward(self._full),
                      terminated=bool(self.world.terminated(self._full)),
                      invariants=tuple(bool(x) for x in self.world.invariants(self._full)))
        self.log.append({"seq": self.sequence, "action": action, "before": list(self._state), "after": list(out.state), "accepted": out.accepted})
        return out
    def snapshot(self): self.counters.snapshots += 1; return copy.deepcopy(self._full)
    def restore(self, snap): self.counters.restores += 1; self._full = copy.deepcopy(snap); self._state = tuple(self.world.observe_state(self._full))
    def state(self): return tuple(self._state)


def make_world(eid):
    for s in SPECS:
        if s["id"] == eid: return SealedWorld(dict(s))
    raise KeyError(eid)

def get_spec(eid):
    for s in SPECS:
        if s["id"] == eid: return dict(s)
    raise KeyError(eid)

def manifest():
    return {"benchmark": "phase21q_sealed_32", "environment_count": len(SPECS),
            "environments": [{"id": s["id"], "category": s["category"], "split": s["split"],
                              "action_ids": make_world(s["id"]).labels(), "n_actions": len(s["roles"]),
                              "n_observed": s["observe_n"], "n_full": len(s["initial"])} for s in SPECS]}
