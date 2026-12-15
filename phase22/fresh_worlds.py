"""Phase 22 fresh qualification benchmark: 30 new unseen environments (15/15 split).

Independent ground-truth implementation; exposed to learners only through the
black-box world interface (initial/labels/try_step/observe_state/reward/...).
Frozen before execution; do not tune against results.
"""
from __future__ import annotations
import copy, random
from phase17.interaction import Counters, GenericEnvironment, Outcome

SPECS = []
def add(eid, cat, split, kind, roles, init, obs_n, params=None):
    SPECS.append({"id": eid, "category": cat, "split": split, "kind": kind,
                  "roles": list(roles), "initial": tuple(init), "observe_n": obs_n,
                  "params": dict(params or {}), "seed": 41000 + len(SPECS) * 43 + sum(ord(c) for c in eid)})


def _step(kind, s, role, p, rng):
    # hidden counters
    if kind == "fcnt_threshold":
        v, h = s
        if role == "add": return (v + 1, h + 1), True
        if role == "take":
            if v > 0: return (v + (1 if h >= 2 else 0), 0), True
            return s, False
        if role == "zero": return (0, 0), True
        return s, False
    if kind == "fcnt_cap":
        v, h = s
        if role == "push": return (v, min(3, h + 1)), True
        if role == "fire":
            if h >= 3: return (v + 1, 0), True
            return s, False
        return s, False
    if kind == "fcnt_balance":
        v, h = s
        if role == "up": return (v, min(4, h + 1)), True
        if role == "down":
            if h > 0: return (v + 1, h - 1), True
            return s, False
        return s, False
    if kind == "fcnt_reset2":
        v, h = s
        if role == "bump": return (v + 1, h + 1), True
        if role == "flush":
            if v > 0: return (v + (1 if h >= 3 else 0), 2), True
            return s, False
        return s, False
    # hidden booleans
    if kind == "fbool_gate":
        x, g = s
        if role == "press":
            if g and x < 4: return (x + 1, g), True
            return s, False
        if role == "pulse": return (x, not g), True
        if role == "reset": return (0, False), True
        return s, False
    if kind == "fbool_latch":
        x, g = s
        if role == "work":
            if g: return (x + 1, g), True
            return s, False
        if role == "on": return (x, True), True
        if role == "off": return (x, False), True
        return s, False
    if kind == "fbool_guard":
        x, g = s
        if role == "step":
            if g and x < 5: return (x + 1, g), True
            return s, False
        if role == "flip": return (x, not g), True
        if role == "clear": return (0, g), True
        return s, False
    if kind == "fbool_sync":
        x, g = s
        if role == "flip": return (x, not g), True
        if role == "sync":
            if g: return (x + 2, g), True
            return s, False
        if role == "dark": return (0, g), True
        return s, False
    # interacting latent
    if kind == "finter_twoflags":
        v, f0, f1 = s
        if role == "a": return (v, not f0, f1), True
        if role == "b": return (v, f0, not f1), True
        if role == "open":
            if f0 and f1: return (v + 1, f0, f1), True
            return s, False
        return s, False
    if kind == "finter_flagcount":
        v, f, c = s
        if role == "flip": return (v, not f, c), True
        if role == "work":
            if f: return (v, f, c + 1), True
            return s, False
        if role == "cash":
            if f and c >= 3: return (v + 2, f, 0), True
            return s, False
        return s, False
    if kind == "finter_modecount":
        v, m, c = s
        if role == "select": return (v, 1 - m, c), True
        if role == "count": return (v, m, c + 1), True
        if role == "claim":
            if m == 1 and c >= 2: return (v + 1, m, 0), True
            return s, False
        return s, False
    if kind == "finter_flagdelay":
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
    # monotonic counters (visible value monotonic)
    if kind == "fmono_bonus":
        v, h = s
        if role == "inc": return (v + 1, h + 1), True
        if role == "claim":
            if v > 0: return (v + (1 if h >= 3 else 0), 0), True
            return s, False
        return s, False
    if kind == "fmono_phase":
        v, h = s
        if role == "tick": return (v + 1, h + 1), True
        if role == "collect":
            if v > 0: return (v + (1 if h >= 2 else 0), 0), True
            return s, False
        return s, False
    if kind == "fmono_carry":
        v, h = s
        if role == "tap": return (v + 1, h + 1), True
        if role == "redeem":
            if v > 0:
                nh = 0 if h >= 4 else h
                return (v + (1 if h >= 4 else 0), nh), True
            return s, False
        return s, False
    if kind == "fmono_reset":
        v, h = s
        if role == "step": return (v + 1, h + 1), True
        if role == "flush":
            if v > 0: return (v + (1 if h >= 3 else 0), 0), True
            return s, False
        return s, False
    # modular
    if kind == "fmod3":
        v, h = s
        if role == "rot": return (v, (h + 1) % 3), True
        if role == "check":
            if h == 2: return (v + 1, h), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    if kind == "fmod4":
        v, h = s
        if role == "advance": return (v, (h + 1) % 4), True
        if role == "check":
            if h == 3: return (v + 1, h), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    if kind == "fmod5":
        v, h = s
        if role == "tick": return (v + (1 if h == 4 else 0), (h + 1) % 5), True
        if role == "dump":
            if h == 0: return (v + 1, h), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    # delayed
    if kind in ("fdelay2", "fdelay3", "fdelay4"):
        v, pending, timer = s
        if role == "start":
            if not pending: return (v, True, p["delay"]), True
            return s, False
        if role == "tick":
            if timer > 0:
                nt = timer - 1
                if nt == 0:
                    if kind == "fdelay3": return (1 - v, False, 0), True
                    return (v + 1, False, 0), True
                return (v, pending, nt), True
            return s, True
        if role == "reset":
            return (0, False, 0), True
        return s, False
    # rare exceptions
    if kind == "frare_visible":
        v = s[0]
        if role == "inc":
            if v == 6: return ((0,), True)
            return ((v + 1,), True)
        if role == "dec": return ((v - 1,), True) if v > 0 else (s, False)
        if role == "reset": return ((0,), True)
        return s, False
    if kind == "frare_hidden":
        v, h = s
        if role == "tap": return (v, min(3, h + 1)), True
        if role == "fire":
            if h == 3: return (v + 1, 0), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    # deep distinguishing proxies
    if kind == "fdeep_cap":
        v, h = s
        if role == "push": return (v, min(2, h + 1)), True
        if role == "fire":
            if h >= 2: return (v + 1, 0), True
            return s, False
        return s, False
    if kind == "fdeep_gate":
        v, h = s
        if role == "cycle": return (v, (h + 1) % 3), True
        if role == "act":
            if h == 2: return (v + 1, h), True
            return s, False
        if role == "reset": return (0, 0), True
        return s, False
    # ambiguous stochastic
    if kind == "famb_gate":
        v = s[0]
        if role == "try":
            if rng.random() < p["p"]: return ((v + 1,), True)
            return s, False
        if role == "poke": return ((max(0, v - 1),), True)
        if role == "reset": return ((0,), True)
        return s, False
    if kind == "famb_flip":
        v = s[0]
        if role == "flip":
            if rng.random() < p["p"]: return ((1 - v,), True)
            return s, False
        if role == "hold": return s, True
        if role == "reset": return ((0,), True)
        return s, False
    # negative controls
    if kind == "fctrl_counter":
        c = s[0]
        if role == "inc": return ((c + 1,), True) if c < 6 else (s, False)
        if role == "dec": return ((c - 1,), True) if c > 0 else (s, False)
        if role == "reset": return ((0,), True)
        return s, False
    if kind == "fctrl_lock":
        key, unl, opened = s
        if role == "pick": return ((True, unl, opened), True) if not key else (s, False)
        if role == "unlock": return ((key, True, opened), True) if key and not unl else (s, False)
        if role == "open": return ((key, unl, True), True) if unl and not opened else (s, False)
        if role == "close": return ((key, unl, False), True) if opened else (s, False)
        return s, False
    raise ValueError(kind)


# 30 envs: 15 dev / 15 holdout
add("f_cnt_dev_a", "fresh_hidden_counter", "dev", "fcnt_threshold", ["add", "take", "zero"], (0, 0), 1)
add("f_cnt_dev_b", "fresh_hidden_counter", "dev", "fcnt_cap", ["push", "fire"], (0, 0), 1)
add("f_cnt_ho_c", "fresh_hidden_counter", "holdout", "fcnt_balance", ["up", "down"], (0, 2), 1)
add("f_cnt_ho_d", "fresh_hidden_counter", "holdout", "fcnt_reset2", ["bump", "flush"], (0, 0), 1, {"note": "nonzero reset"})
add("f_bool_dev_a", "fresh_hidden_boolean", "dev", "fbool_gate", ["press", "pulse", "reset"], (0, False), 1)
add("f_bool_dev_b", "fresh_hidden_boolean", "dev", "fbool_latch", ["work", "on", "off"], (0, False), 1)
add("f_bool_ho_c", "fresh_hidden_boolean", "holdout", "fbool_guard", ["step", "flip", "clear"], (0, True), 1)
add("f_bool_ho_d", "fresh_hidden_boolean", "holdout", "fbool_sync", ["flip", "sync", "dark"], (0, False), 1)
add("f_inter_dev_a", "fresh_interacting_latent", "dev", "finter_twoflags", ["a", "b", "open"], (0, False, False), 1)
add("f_inter_dev_b", "fresh_interacting_latent", "dev", "finter_flagcount", ["flip", "work", "cash"], (0, False, 0), 1)
add("f_inter_ho_c", "fresh_interacting_latent", "holdout", "finter_modecount", ["select", "count", "claim"], (0, 0, 0), 1, {"note": "mode+counter pair"})
add("f_inter_ho_d", "fresh_interacting_latent", "holdout", "finter_flagdelay", ["flip", "arm", "tick", "clear"], (0, False, False, 0), 1)
add("f_mono_dev_a", "fresh_monotonic_counter", "dev", "fmono_bonus", ["inc", "claim"], (0, 0), 1)
add("f_mono_dev_b", "fresh_monotonic_counter", "dev", "fmono_phase", ["tick", "collect"], (0, 1), 1)
add("f_mono_ho_c", "fresh_monotonic_counter", "holdout", "fmono_carry", ["tap", "redeem"], (0, 0), 1)
add("f_mono_ho_d", "fresh_monotonic_counter", "holdout", "fmono_reset", ["step", "flush"], (0, 0), 1)
add("f_mod_dev_a", "fresh_modular", "dev", "fmod3", ["rot", "check", "reset"], (0, 0), 1)
add("f_mod_dev_b", "fresh_modular", "dev", "fmod4", ["advance", "check", "reset"], (0, 0), 1)
add("f_mod_ho_c", "fresh_modular", "holdout", "fmod5", ["tick", "dump", "reset"], (0, 0), 1)
add("f_delay_dev_a", "fresh_delayed", "dev", "fdelay2", ["start", "tick", "reset"], (0, False, 0), 1, {"delay": 2})
add("f_delay_ho_b", "fresh_delayed", "holdout", "fdelay3", ["start", "tick", "reset"], (0, False, 0), 1, {"delay": 3})
add("f_delay_ho_c", "fresh_delayed", "holdout", "fdelay4", ["start", "tick", "reset"], (0, False, 0), 1, {"delay": 4})
add("f_rare_dev_a", "fresh_rare_exception", "dev", "frare_visible", ["inc", "dec", "reset"], (0,), 1)
add("f_rare_ho_b", "fresh_rare_exception", "holdout", "frare_hidden", ["tap", "fire", "reset"], (0, 0), 1)
add("f_deep_dev_a", "fresh_deep_distinguishing", "dev", "fdeep_cap", ["push", "fire"], (0, 0), 1)
add("f_deep_ho_b", "fresh_deep_distinguishing", "holdout", "fdeep_gate", ["cycle", "act", "reset"], (0, 0), 1)
add("f_amb_dev_a", "fresh_ambiguous", "dev", "famb_gate", ["try", "poke", "reset"], (0,), 1, {"p": 0.4})
add("f_amb_ho_b", "fresh_ambiguous", "holdout", "famb_flip", ["flip", "hold", "reset"], (0,), 1, {"p": 0.55})
add("f_ctrl_dev_a", "fresh_negative_control", "dev", "fctrl_counter", ["inc", "dec", "reset"], (0,), 1)
add("f_ctrl_ho_b", "fresh_negative_control", "holdout", "fctrl_lock", ["pick", "unlock", "open", "close"], (False, False, False), 3)


def _labels_for(spec):
    rng = random.Random(spec["seed"])
    labels = []
    for i, role in enumerate(spec["roles"]):
        token = "".join(rng.choice("abcdefghjkmnpqrstuvwxyz") for _ in range(4))
        labels.append(f"{token}{i}")
    rng.shuffle(labels)
    return labels, {lab: role for lab, role in zip(labels, spec["roles"])}


class FreshWorld(GenericEnvironment):
    capabilities = {"inspect": True, "observe": True, "execute": True, "reset": True, "snapshot": True, "restore": True}
    def __init__(self, spec):
        self.spec = spec; self.kind = spec["kind"]; self.params = dict(spec["params"])
        self._initial = tuple(spec["initial"]); self._observe_n = spec["observe_n"]
        self._labels, self._role_by_label = _labels_for(spec)
        self._rng = random.Random(spec["seed"] * 7919 + 5)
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


def make_world(eid):
    for s in SPECS:
        if s["id"] == eid: return FreshWorld(dict(s))
    raise KeyError(eid)

def get_spec(eid):
    for s in SPECS:
        if s["id"] == eid: return dict(s)
    raise KeyError(eid)

def manifest():
    return {"benchmark": "phase22_fresh_30", "environment_count": len(SPECS),
            "environments": [{"id": s["id"], "category": s["category"], "split": s["split"],
                              "action_ids": make_world(s["id"]).labels(), "n_actions": len(s["roles"]),
                              "n_observed": s["observe_n"], "n_full": len(s["initial"])} for s in SPECS]}
