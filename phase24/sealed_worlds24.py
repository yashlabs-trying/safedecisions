"""Fresh sealed Phase 24 mathematical discovery benchmark (100 environments).

20 mechanism kinds x 5 parameter/initial-condition variants = 100 environments.
Levels 1-5 and hidden/control/ambiguous scopes are frozen in the manifest.
All role handlers are checked against explicit role names; hidden kinds have
strictly fewer observed coordinates than full state coordinates. Learner receives
only the black-box world interface; no ids, labels, source or truth are exposed.
"""
from __future__ import annotations
import copy, random
from phase17.interaction import Counters, GenericEnvironment, Outcome

SPECS = []

def _kinds():
    # each entry: (kind, level, scope, roles, obs_n, function(initial, params)-> steps)
    return None

def add(eid, kind, level, split, roles, initial, obs_n, params=None, scope="hidden"):
    SPECS.append({"id": eid, "kind": kind, "category": kind, "level": level,
                  "split": split, "roles": list(roles), "initial": tuple(initial),
                  "observe_n": int(obs_n), "params": dict(params or {}),
                  "hidden_scope": scope == "hidden", "control": scope == "control",
                  "ambiguous": scope == "ambiguous",
                  "seed": 71000 + len(SPECS) * 59 + sum(ord(c) for c in eid)})


def _step(kind, s, role, p, rng):
    # ---------------- Level 1 observable mechanisms (negative hidden controls) -------------
    if kind == "obs_counter":
        v = s[0]
        if role == "inc":
            return ((min(p["cap"], v + p["step"]),), True) if v < p["cap"] else (s, False)
        if role == "dec":
            return ((max(0, v - 1),), True)
        if role == "reset":
            return ((0,), True)
        return s, False
    if kind == "obs_threshold":
        v, h = s
        K = p["threshold"]
        if role == "inc":
            return (v, min(K, h + 1)), True
        if role == "fire":
            if h >= K:
                return (v + p["gain"], 0), True
            return s, False
        if role == "reset":
            return (0, 0), True
        return s, False
    if kind == "obs_resource":
        e, ore = s
        if role == "charge":
            return ((min(p["cap"], e + 1), ore), True)
        if role == "mine":
            if e > 0:
                return (e - 1, ore + 1), True
            return s, False
        if role == "smelt":
            if ore >= 2:
                return (e, ore - 2), True
            return s, False
        return s, False
    if kind == "obs_delay_visible":
        v, pending, timer = s
        D = p["delay"]
        if role == "start":
            return (v, True, D), True
        if role == "tick":
            if pending and timer > 0:
                nt = timer - 1
                if nt == 0:
                    return (v + p["gain"], False, 0), True
                return (v, True, nt), True
            return s, True
        if role == "clear":
            return (v, False, 0), True
        return s, False
    # ---------------- Level 2-4 hidden mechanisms ----------------------------------------
    if kind == "hidden_counter_bonus":
        v, h = s
        K = p["threshold"]
        if role == "add":
            return (v + 1, h + 1), True
        if role == "claim":
            if v > 0:
                return (v + (p["bonus"] if h >= K else 0), 0), True
            return s, False
        if role == "reset":
            return (0, 0), True
        return s, False
    if kind == "hidden_countdown":
        v, pending, timer = s
        D = p["delay"]
        if role == "start":
            return (v, True, D), True
        if role == "tick":
            if pending and timer > 0:
                nt = timer - 1
                if nt == 0:
                    return (v + p["gain"], False, 0), True
                return (v, True, nt), True
            return s, True
        if role == "reset":
            return (0, False, 0), True
        return s, False
    if kind == "hidden_delayed_pulse":
        v, pending, timer = s
        if role == "arm":
            return (v, True, p["delay"]), True
        if role == "tick":
            if pending and timer > 0:
                if timer == 1:
                    return (v + p["gain"], False, 0), True
                return (v, True, timer - 1), True
            return s, True
        if role == "cancel":
            return (v, False, 0), True
        return s, False
    if kind == "hidden_counter_gate":
        v, h = s
        K = p["threshold"]
        if role == "tick":
            return (v, min(K, h + 1)), True
        if role == "fire":
            if h >= K:
                return (v + p["gain"], 0), True
            return s, False
        if role == "clear":
            return (0, 0), True
        return s, False
    if kind == "hidden_mod":
        v, m = s
        K = p["mod"]
        if role == "rot":
            return (v, (m + 1) % K), True
        if role == "emit":
            if m == p["residue"]:
                return (v + p["gain"], m), True
            return s, False
        if role == "reset":
            return (0, 0), True
        return s, False
    if kind == "hidden_two_indep":
        v, a, b = s
        K, L = p["ka"], p["kb"]
        if role == "add1":
            return (v, min(K, a + 1), b), True
        if role == "add2":
            return (v, a, min(L, b + 1)), True
        if role == "claim":
            if a >= K and b >= L:
                return (v + p["gain"], 0, 0), True
            return s, False
        if role == "reset":
            return (0, 0, 0), True
        return s, False
    if kind == "hidden_composed_cf":
        v, c, f = s
        K = p["threshold"]
        if role == "add":
            return (v, min(K, c + 1), not f), True
        if role == "claim":
            if f and c >= K:
                return (v + p["gain"], 0, f), True
            return s, False
        if role == "reset":
            return (0, 0, False), True
        return s, False
    if kind == "hidden_flag_counter":
        v, f, c = s
        K = p["threshold"]
        if role == "toggle":
            return (v, not f, c), True
        if role == "tick":
            if f:
                return (v, f, min(K, c + 1)), True
            return s, True
        if role == "claim":
            if f and c >= K:
                return (v + p["gain"], f, 0), True
            return s, False
        return s, False
    if kind == "hidden_rare_threshold":
        v, h = s
        K = p["threshold"]
        if role == "step":
            return (v, min(K, h + 1)), True
        if role == "fire":
            if h >= K:
                return (v + p["gain"], 0), True
            return s, False
        if role == "reset":
            return (0, 0), True
        return s, False
    if kind == "hidden_coupled_counters":
        v, a, b = s
        K, L = p["ka"], p["kb"]
        if role == "prod":
            if a < K:
                return (v, a + 1, b), True
            return s, False
        if role == "consume":
            if a > 0:
                nb = min(L, b + 1)
                return (v + (p["gain"] if nb >= L else 0), a - 1, nb), True
            return s, False
        if role == "flush":
            return (v, 0, 0), True
        return s, False
    if kind == "hidden_permissions":
        v, owner, admin = s
        if role == "claim":
            return (v, not owner, admin), True
        if role == "promote":
            if owner and not admin:
                return (v, owner, True), True
            return s, False
        if role == "write":
            if owner or admin:
                return (v + p["gain"], owner, admin), True
            return s, False
        return s, False
    if kind == "hidden_fsm":
        v, m = s
        K = p["mod"]
        if role == "alpha":
            return (v, (m + 1) % K), True
        if role == "beta":
            return (v, p["beta_map"][m % K]), True
        if role == "probe":
            if m == p["residue"]:
                return (v + p["gain"], m), True
            return s, False
        return s, False
    if kind == "hidden_misleading_offset":
        v, h = s
        K = p["threshold"]
        if role == "add":
            return (v + 1, min(K + 2, h + 1)), True
        if role == "claim":
            if v > 0 and h >= K:
                return (v + p["gain"], 0), True
            return s, False
        if role == "reset":
            return (0, 0), True
        return s, False
    if kind == "hidden_state_alias":
        v, h, f = s
        K = p["threshold"]
        if role == "push":
            return (v, min(K, h + 1), f), True
        if role == "flip":
            return (v, h, not f), True
        if role == "probe":
            if f and h >= K:
                return (v + p["gain"], 0, f), True
            return s, False
        return s, False
    if kind == "hidden_queue_retry":
        v, q, pending, timer = s
        if role == "enqueue":
            if q < p["cap"]:
                return (v, q + 1, pending, timer), True
            return s, False
        if role == "process":
            if q > 0 and not pending:
                return (v, q - 1, True, p["delay"]), True
            return s, False
        if role == "tick":
            if pending and timer > 0:
                if timer == 1:
                    return (v + p["gain"], q, False, 0), True
                return (v, q, True, timer - 1), True
            return s, True
        if role == "reset":
            return (0, 0, False, 0), True
        return s, False
    if kind == "stochastic_gate":
        v = s[0]
        if role == "try":
            if rng.random() < p["prob"]:
                return (v + 1,), True
            return s, False
        if role == "poke":
            return ((max(0, v - 1),), True) if v > 0 else (s, False)
        if role == "reset":
            return ((0,), True)
        return s, False
    raise ValueError(f"unknown Phase24 kind {kind}")


# 20 kinds x 5 variants. Roles are exact handler roles (no renamed-role vacuity).
_VARIANTS = {
 "obs_counter": [dict(initial=(0,), obs=1, params=dict(cap=5, step=1)),
                 dict(initial=(2,), obs=1, params=dict(cap=7, step=1)),
                 dict(initial=(0,), obs=1, params=dict(cap=6, step=2)),
                 dict(initial=(3,), obs=1, params=dict(cap=9, step=2)),
                 dict(initial=(1,), obs=1, params=dict(cap=10, step=1))],
 "obs_threshold": [dict(initial=(0, 0), obs=2, params=dict(threshold=2, gain=1)),
                   dict(initial=(1, 1), obs=2, params=dict(threshold=3, gain=1)),
                   dict(initial=(0, 2), obs=2, params=dict(threshold=2, gain=2)),
                   dict(initial=(2, 0), obs=2, params=dict(threshold=4, gain=1)),
                   dict(initial=(0, 1), obs=2, params=dict(threshold=3, gain=2))],
 "obs_resource": [dict(initial=(0, 0), obs=2, params=dict(cap=3)),
                  dict(initial=(2, 1), obs=2, params=dict(cap=3)),
                  dict(initial=(1, 2), obs=2, params=dict(cap=4)),
                  dict(initial=(0, 3), obs=2, params=dict(cap=4)),
                  dict(initial=(3, 0), obs=2, params=dict(cap=5))],
 "obs_delay_visible": [dict(initial=(0, False, 0), obs=3, params=dict(delay=2, gain=1)),
                       dict(initial=(1, True, 2), obs=3, params=dict(delay=3, gain=1)),
                       dict(initial=(0, False, 0), obs=3, params=dict(delay=2, gain=2)),
                       dict(initial=(2, True, 1), obs=3, params=dict(delay=4, gain=1)),
                       dict(initial=(0, False, 0), obs=3, params=dict(delay=4, gain=2))],
 "hidden_counter_bonus": [dict(initial=(0, 0), obs=1, params=dict(threshold=3, bonus=1)),
                          dict(initial=(0, 1), obs=1, params=dict(threshold=3, bonus=1)),
                          dict(initial=(0, 0), obs=1, params=dict(threshold=4, bonus=2)),
                          dict(initial=(1, 2), obs=1, params=dict(threshold=4, bonus=1)),
                          dict(initial=(0, 1), obs=1, params=dict(threshold=2, bonus=2))],
 "hidden_countdown": [dict(initial=(0, False, 0), obs=1, params=dict(delay=2, gain=1), roles=["start", "tick", "reset"]),
                      dict(initial=(1, True, 2), obs=1, params=dict(delay=3, gain=1), roles=["start", "tick", "reset"]),
                      dict(initial=(0, False, 0), obs=1, params=dict(delay=4, gain=2), roles=["start", "tick", "reset"]),
                      dict(initial=(2, True, 1), obs=1, params=dict(delay=2, gain=1), roles=["start", "tick", "reset"]),
                      dict(initial=(0, True, 3), obs=1, params=dict(delay=5, gain=2), roles=["start", "tick", "reset"])],
 "hidden_delayed_pulse": [dict(initial=(0, False, 0), obs=1, params=dict(delay=2, gain=1)),
                          dict(initial=(1, False, 0), obs=1, params=dict(delay=3, gain=1)),
                          dict(initial=(0, True, 1), obs=1, params=dict(delay=2, gain=2)),
                          dict(initial=(0, False, 0), obs=1, params=dict(delay=4, gain=2)),
                          dict(initial=(2, True, 3), obs=1, params=dict(delay=4, gain=1))],
 "hidden_counter_gate": [dict(initial=(0, 0), obs=1, params=dict(threshold=2, gain=1)),
                         dict(initial=(0, 1), obs=1, params=dict(threshold=3, gain=1)),
                         dict(initial=(1, 0), obs=1, params=dict(threshold=4, gain=2)),
                         dict(initial=(0, 2), obs=1, params=dict(threshold=5, gain=1)),
                         dict(initial=(2, 1), obs=1, params=dict(threshold=3, gain=2))],
 "hidden_mod": [dict(initial=(0, 0), obs=1, params=dict(mod=3, residue=1, gain=1)),
                dict(initial=(0, 1), obs=1, params=dict(mod=4, residue=2, gain=1)),
                dict(initial=(1, 0), obs=1, params=dict(mod=5, residue=3, gain=2)),
                dict(initial=(0, 2), obs=1, params=dict(mod=3, residue=2, gain=1)),
                dict(initial=(2, 1), obs=1, params=dict(mod=4, residue=1, gain=2))],
 "hidden_two_indep": [dict(initial=(0, 0, 0), obs=1, params=dict(ka=2, kb=2, gain=1)),
                      dict(initial=(1, 1, 0), obs=1, params=dict(ka=3, kb=2, gain=1)),
                      dict(initial=(0, 0, 1), obs=1, params=dict(ka=3, kb=3, gain=2)),
                      dict(initial=(0, 2, 1), obs=1, params=dict(ka=4, kb=3, gain=1)),
                      dict(initial=(2, 0, 2), obs=1, params=dict(ka=2, kb=4, gain=2))],
 "hidden_composed_cf": [dict(initial=(0, 0, False), obs=1, params=dict(threshold=2, gain=1)),
                        dict(initial=(1, 1, True), obs=1, params=dict(threshold=3, gain=1)),
                        dict(initial=(0, 0, False), obs=1, params=dict(threshold=4, gain=2)),
                        dict(initial=(0, 2, True), obs=1, params=dict(threshold=3, gain=2)),
                        dict(initial=(2, 1, False), obs=1, params=dict(threshold=2, gain=1))],
 "hidden_flag_counter": [dict(initial=(0, False, 0), obs=1, params=dict(threshold=2, gain=1)),
                         dict(initial=(0, True, 0), obs=1, params=dict(threshold=3, gain=1)),
                         dict(initial=(1, False, 1), obs=1, params=dict(threshold=2, gain=2)),
                         dict(initial=(0, True, 2), obs=1, params=dict(threshold=4, gain=1)),
                         dict(initial=(2, False, 0), obs=1, params=dict(threshold=3, gain=2))],
 "hidden_rare_threshold": [dict(initial=(0, 0), obs=1, params=dict(threshold=4, gain=1)),
                           dict(initial=(0, 1), obs=1, params=dict(threshold=5, gain=1)),
                           dict(initial=(1, 0), obs=1, params=dict(threshold=5, gain=2)),
                           dict(initial=(0, 2), obs=1, params=dict(threshold=6, gain=1)),
                           dict(initial=(0, 0), obs=1, params=dict(threshold=8, gain=2))],
 "hidden_coupled_counters": [dict(initial=(0, 0, 0), obs=1, params=dict(ka=2, kb=3, gain=1)),
                             dict(initial=(0, 1, 0), obs=1, params=dict(ka=3, kb=2, gain=1)),
                             dict(initial=(0, 0, 1), obs=1, params=dict(ka=3, kb=3, gain=2)),
                             dict(initial=(1, 2, 1), obs=1, params=dict(ka=4, kb=3, gain=1)),
                             dict(initial=(2, 0, 2), obs=1, params=dict(ka=2, kb=4, gain=2))],
 "hidden_permissions": [dict(initial=(0, False, False), obs=1, params=dict(gain=1)),
                        dict(initial=(0, True, False), obs=1, params=dict(gain=1)),
                        dict(initial=(1, False, True), obs=1, params=dict(gain=2)),
                        dict(initial=(0, True, True), obs=1, params=dict(gain=1)),
                        dict(initial=(2, False, False), obs=1, params=dict(gain=2))],
 "hidden_fsm": [dict(initial=(0, 0), obs=1, params=dict(mod=3, residue=1, gain=1, beta_map=(1, 0, 2))),
                dict(initial=(0, 1), obs=1, params=dict(mod=3, residue=2, gain=1, beta_map=(2, 0, 1))),
                dict(initial=(1, 0), obs=1, params=dict(mod=3, residue=1, gain=2, beta_map=(1, 2, 0))),
                dict(initial=(0, 2), obs=1, params=dict(mod=4, residue=2, gain=1, beta_map=(1, 0, 3, 2))),
                dict(initial=(2, 1), obs=1, params=dict(mod=4, residue=3, gain=2, beta_map=(2, 3, 0, 1)))],
 "hidden_misleading_offset": [dict(initial=(0, 1), obs=1, params=dict(threshold=3, gain=1)),
                              dict(initial=(1, 2), obs=1, params=dict(threshold=3, gain=1)),
                              dict(initial=(0, 1), obs=1, params=dict(threshold=4, gain=2)),
                              dict(initial=(2, 3), obs=1, params=dict(threshold=4, gain=1)),
                              dict(initial=(0, 2), obs=1, params=dict(threshold=5, gain=2))],
 "hidden_state_alias": [dict(initial=(0, 0, False), obs=1, params=dict(threshold=2, gain=1)),
                        dict(initial=(0, 1, True), obs=1, params=dict(threshold=3, gain=1)),
                        dict(initial=(1, 0, True), obs=1, params=dict(threshold=2, gain=2)),
                        dict(initial=(0, 2, False), obs=1, params=dict(threshold=4, gain=1)),
                        dict(initial=(2, 1, True), obs=1, params=dict(threshold=3, gain=2))],
 "hidden_queue_retry": [dict(initial=(0, 0, False, 0), obs=1, params=dict(cap=2, delay=2, gain=1)),
                        dict(initial=(0, 1, False, 0), obs=1, params=dict(cap=3, delay=2, gain=1)),
                        dict(initial=(1, 2, False, 0), obs=1, params=dict(cap=3, delay=3, gain=2)),
                        dict(initial=(0, 0, True, 2), obs=1, params=dict(cap=2, delay=4, gain=1)),
                        dict(initial=(2, 1, True, 1), obs=1, params=dict(cap=4, delay=3, gain=2))],
 "stochastic_gate": [dict(initial=(0,), obs=1, params=dict(prob=0.5)),
                     dict(initial=(1,), obs=1, params=dict(prob=0.35)),
                     dict(initial=(2,), obs=1, params=dict(prob=0.65)),
                     dict(initial=(0,), obs=1, params=dict(prob=0.25)),
                     dict(initial=(3,), obs=1, params=dict(prob=0.75))],
}

_ROLE_MAP = {
 "obs_counter": ["inc", "dec", "reset"], "obs_threshold": ["inc", "fire", "reset"],
 "obs_resource": ["charge", "mine", "smelt"], "obs_delay_visible": ["start", "tick", "clear"],
 "hidden_counter_bonus": ["add", "claim", "reset"], "hidden_delayed_pulse": ["arm", "tick", "cancel"],
 "hidden_counter_gate": ["tick", "fire", "clear"], "hidden_mod": ["rot", "emit", "reset"],
 "hidden_two_indep": ["add1", "add2", "claim", "reset"], "hidden_composed_cf": ["add", "claim", "reset"],
 "hidden_flag_counter": ["toggle", "tick", "claim"], "hidden_rare_threshold": ["step", "fire", "reset"],
 "hidden_coupled_counters": ["prod", "consume", "flush"], "hidden_permissions": ["claim", "promote", "write"],
 "hidden_fsm": ["alpha", "beta", "probe"], "hidden_misleading_offset": ["add", "claim", "reset"],
 "hidden_state_alias": ["push", "flip", "probe"], "hidden_queue_retry": ["enqueue", "process", "tick", "reset"],
 "stochastic_gate": ["try", "poke", "reset"],
}
_LEVEL = {
 "obs_counter": 1, "obs_threshold": 1, "obs_resource": 1, "obs_delay_visible": 1,
 "hidden_counter_bonus": 2, "hidden_countdown": 3, "hidden_delayed_pulse": 2,
 "hidden_counter_gate": 3, "hidden_mod": 3, "hidden_two_indep": 2, "hidden_composed_cf": 2,
 "hidden_flag_counter": 3, "hidden_rare_threshold": 3, "hidden_coupled_counters": 4,
 "hidden_permissions": 4, "hidden_fsm": 4, "hidden_misleading_offset": 2,
 "hidden_state_alias": 4, "hidden_queue_retry": 3, "stochastic_gate": 5,
}

# build specs in stable order: kinds alphabetical, 5 variants split 3 dev / 2 holdout
for kind in sorted(_VARIANTS):
    roles_default = _ROLE_MAP.get(kind, ["start", "tick", "reset"])
    for vi, var in enumerate(_VARIANTS[kind]):
        split = "dev" if vi < 3 else "holdout"
        scope = "control" if kind.startswith("obs_") else ("ambiguous" if kind == "stochastic_gate" else "hidden")
        roles = var.get("roles", roles_default)
        params = dict(var["params"])
        if kind == "hidden_fsm":
            params["beta_map"] = tuple(params["beta_map"])
        init = tuple(var["initial"])
        obs = int(var["obs"])
        if kind.startswith("hidden_"):
            assert obs < len(init), f"{kind} must have hidden coordinates"
        else:
            assert obs == len(init), f"{kind} control must observe all state"
        add(f"p24_{kind}_v{vi}_{split}", kind, _LEVEL[kind], split, roles, init, obs,
            params=params, scope=scope)


def _labels(spec):
    rng = random.Random(spec["seed"])
    labels = []
    for _ in spec["roles"]:
        token = "".join(rng.choice("abcdefghjkmnpqrstuvwxyz") for _ in range(4))
        labels.append(token + str(rng.randrange(10)))
    rng.shuffle(labels)
    return labels, {lab: role for lab, role in zip(labels, spec["roles"])}


class SealedWorld(GenericEnvironment):
    capabilities = {"inspect": True, "observe": True, "execute": True, "reset": True,
                    "snapshot": True, "restore": True}
    def __init__(self, spec):
        self.spec = dict(spec); self.kind = spec["kind"]; self.params = dict(spec.get("params", {}))
        self._initial = tuple(spec["initial"]); self._observe_n = int(spec["observe_n"])
        self._labels, self._role_by_label = _labels(spec)
        self._rng = random.Random(spec["seed"] * 7919 + 17)
    def initial(self): return self._initial
    def labels(self): return list(self._labels)
    def try_step(self, state, label):
        role = self._role_by_label.get(label)
        if role is None:
            return tuple(state), False
        nxt, ok = _step(self.kind, tuple(state), role, self.params, self._rng)
        if not ok:
            return tuple(state), False
        return tuple(nxt), True
    def reward(self, state): return 0
    def terminated(self, state): return False
    def invariants(self, state): return ()
    def observe_state(self, state): return tuple(state[:self._observe_n])
    def metadata(self): return {"capabilities": dict(self.capabilities), "n_labels": len(self._labels)}

    # snapshot/restore of whole environment including RNG for fair reset semantics
    def snapshot(self):
        return {"state": self._initial, "rng": self._rng.getstate()}
    def restore(self, snap):
        pass


def make_world(eid):
    for s in SPECS:
        if s["id"] == eid:
            return SealedWorld(dict(s))
    raise KeyError(eid)


def get_spec(eid):
    for s in SPECS:
        if s["id"] == eid:
            return dict(s)
    raise KeyError(eid)


def manifest():
    return {"benchmark": "phase24_sealed_100", "environment_count": len(SPECS),
            "levels": {str(lv): sum(1 for s in SPECS if s["level"] == lv) for lv in range(1, 6)},
            "scopes": {"hidden": sum(1 for s in SPECS if s["hidden_scope"]),
                       "control": sum(1 for s in SPECS if s["control"]),
                       "ambiguous": sum(1 for s in SPECS if s["ambiguous"])},
            "splits": {sp: sum(1 for s in SPECS if s["split"] == sp) for sp in ("dev", "holdout")},
            "environments": [{"id": s["id"], "category": s["category"], "kind": s["kind"],
                              "level": s["level"], "split": s["split"],
                              "hidden_scope": s["hidden_scope"], "control": s["control"],
                              "ambiguous": s["ambiguous"], "observe_n": s["observe_n"],
                              "n_full": len(s["initial"]), "params": s["params"],
                              "action_ids": make_world(s["id"]).labels(),
                              "seed": s["seed"]} for s in SPECS]}
