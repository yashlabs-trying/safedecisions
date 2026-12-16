"""Fresh sealed Phase 25 benchmark (100 environments, frozen before final runs).

Distribution: 25 discrete symbolic (20 hidden + 5 observable controls),
25 mathematical dynamic (observable affine difference systems),
25 hybrid symbolic-mathematical (hidden guarded/coupled mechanisms),
15 interacting hidden-state, 10 ambiguous/unsupported.
The learner sees only the black-box interface; no ids/labels/source/truth.
"""
from __future__ import annotations
import copy, random
from phase17.interaction import Counters, GenericEnvironment, Outcome
from phase24 import sealed_worlds24 as Q

SPECS = []
STABLE_MAPS = [(0, 1, -1, 0), (0, 1, 1, 0), (-1, 0, 0, -1), (1, 0, 0, 0), (0, 0, 0, 1),
               (1, 1, 0, 0), (1, 0, 0, -1), (0, -1, 1, 0)]

def _add(eid, kind, category, level, split, roles, initial, obs_n, params, scope):
    SPECS.append({"suite": "sealed25", "id": eid, "kind": kind, "category": category,
                  "level": level, "split": split, "roles": list(roles), "initial": tuple(initial),
                  "observe_n": int(obs_n), "params": dict(params),
                  "hidden_scope": scope == "hidden", "control": scope == "control",
                  "ambiguous": scope == "ambiguous",
                  "seed": 880000 + len(SPECS) * 83 + sum(ord(c) for c in eid)})

def _existing(kind, prefix, idx, category, level, scope, tanh=0):
    base = Q._VARIANTS[kind][(idx * 2 + tanh) % 5]
    params = copy.deepcopy(base.get("params", {})); init = list(base["initial"])
    if kind == "hidden_counter_bonus": params["threshold"] = 2 + ((idx + tanh) % 4); params["bonus"] = 1 + (idx % 2)
    elif kind == "hidden_rare_threshold": params["threshold"] = 4 + ((idx + tanh) % 5); params["gain"] = 1 + (idx % 2)
    elif kind == "hidden_mod": params["mod"] = 3 + ((idx + tanh) % 3); params["residue"] = (idx + 1) % params["mod"]
    elif kind == "hidden_counter_gate": params["threshold"] = 2 + ((idx + tanh) % 4); params["gain"] = 1 + (idx % 2)
    elif kind == "hidden_flag_counter": params["threshold"] = 2 + ((idx + tanh) % 3); params["gain"] = 1 + (idx % 2)
    elif kind in ("hidden_coupled_counters", "hidden_two_indep"):
        params["ka"] = 2 + ((idx + tanh) % 3); params["kb"] = 2 + ((idx // 2 + tanh) % 3); params["gain"] = 1 + (idx % 2)
    elif kind == "hidden_composed_cf": params["threshold"] = 2 + ((idx + tanh) % 3); params["gain"] = 1 + (idx % 2)
    elif kind == "hidden_fsm":
        if "mod" in params and params.get("mod") == 3:
            params["beta_map"] = [(1, 0, 2), (2, 0, 1), (1, 2, 0)][(idx + tanh) % 3]
        elif "mod" in params and params.get("mod") == 4:
            params["beta_map"] = [(1, 0, 3, 2), (2, 3, 0, 1)][(idx + tanh) % 2]
    roles = Q._ROLE_MAP.get(kind, ["start", "tick", "reset"])
    if kind == "hidden_fsm": roles = ["alpha", "beta", "probe"]
    obs = len(init) if scope == "control" else (Q._VARIANT_OBS if False else 1)
    if scope == "control": obs = len(init)
    if kind.startswith("obs_"): obs = len(init)
    params = {k: (tuple(v) if isinstance(v, list) else v) for k, v in params.items()}
    split = "dev" if idx % 5 < 3 else "holdout"
    _add(f"{prefix}_{kind}_{idx}", kind, category, level, split, roles, init, obs, params, scope)

# 25 discrete symbolic: 20 hidden + 5 observable controls
for i in range(5):
    _existing("hidden_fsm", "p25_disc", i, "discrete_symbolic", 4, "hidden", 0)
    _existing("hidden_permissions", "p25_disc", i, "discrete_symbolic", 4, "hidden", 1)
    _existing("hidden_queue_retry", "p25_disc", i, "discrete_symbolic", 3, "hidden", 2)
    _existing("hidden_rare_threshold", "p25_disc", i, "discrete_symbolic", 3, "hidden", 3)
    _existing("obs_counter", "p25_disc", i, "discrete_symbolic", 1, "control", 2)

# 25 mathematical dynamic: observable affine difference systems
for i in range(25):
    rng = random.Random(950001 + i * 71)
    roles = ["impulse", "kick", "reset"]
    maps = {}
    for ri, role in enumerate(roles):
        m = STABLE_MAPS[(i + ri * 2) % len(STABLE_MAPS)]
        maps[role] = (m[0], m[1], (i + ri) % 5 - 2, m[2], m[3], (i * 2 + ri) % 5 - 2)
    init = (i % 4 - 1, (i // 2) % 4 - 1)
    split = "dev" if i % 5 < 3 else "holdout"
    _add(f"p25_math_affine2_{i}", "math_affine2", "mathematical_dynamic", 2, split, roles,
         init, 2, {"maps": maps}, "control")

# 25 hybrid symbolic-mathematical: hidden guarded/coupled mechanisms
for i in range(5):
    _existing("hidden_composed_cf", "p25_hybrid", i, "hybrid_symbolic_mathematical", 2, "hidden", 1)
    _existing("hidden_state_alias", "p25_hybrid", i, "hybrid_symbolic_mathematical", 4, "hidden", 3)
    _existing("hidden_flag_counter", "p25_hybrid", i, "hybrid_symbolic_mathematical", 3, "hidden", 0)
    _existing("hidden_two_indep", "p25_hybrid", i, "hybrid_symbolic_mathematical", 3, "hidden", 2)
    _existing("hidden_coupled_counters", "p25_hybrid", i, "hybrid_symbolic_mathematical", 4, "hidden", 1)

# 15 interacting hidden-state environments
for i in range(3):
    _existing("hidden_two_indep", "p25_interact", i, "interacting_hidden_state", 4, "hidden", 1)
    _existing("hidden_coupled_counters", "p25_interact", i, "interacting_hidden_state", 4, "hidden", 2)
    _existing("hidden_state_alias", "p25_interact", i, "interacting_hidden_state", 4, "hidden", 2)
    _existing("hidden_flag_counter", "p25_interact", i, "interacting_hidden_state", 4, "hidden", 3)
    _existing("hidden_fsm", "p25_interact", i, "interacting_hidden_state", 4, "hidden", 1)

# 10 ambiguous/unsupported: 5 stochastic + 5 irregular deterministic hidden FSM outside grammar
for i in range(5):
    roles = ["try", "poke", "reset"]
    split = "dev" if i < 3 else "holdout"
    _add(f"p25_amb_stochastic_{i}", "stochastic_gate", "ambiguous_unsupported", 5, split, roles,
         (i % 3,), 1, {"prob": 0.25 + 0.1 * i}, "ambiguous")
    _add(f"p25_amb_irregular_{i}", "unsupported_irregular", "ambiguous_unsupported", 5, split,
         ["a", "b", "c"], (i % 2, i), 1, {"mod": 7 + i % 3, "seed_offset": i}, "ambiguous")

def _labels(spec):
    rng = random.Random(spec["seed"]); labels = []
    for _ in spec["roles"]:
        token = "".join(rng.choice("abcdefghjkmnpqrstuvwxyz") for _ in range(4))
        labels.append(token + str(rng.randrange(10)))
    rng.shuffle(labels)
    return labels, {lab: role for lab, role in zip(labels, spec["roles"])}

def _step25(kind, s, role, p, rng):
    if kind == "math_affine2":
        mp = p["maps"].get(role)
        if mp is None: return s, False
        x, v = s
        ax, bx, cx, av, bv, cv = mp
        return (ax * x + bx * v + cx, av * x + bv * v + cv), True
    if kind == "unsupported_irregular":
        x, h = s; mod = p["mod"]
        if role == "a":
            h = (3 * h + 1) % mod
            x = x + (1 if h >= mod // 2 else 0)
        elif role == "b":
            h = (5 * h + 2) % mod
            x = x + (1 if h % 2 == 0 else 0)
        elif role == "c":
            h = (h * 2 + 3) % mod
            x = x + (1 if h in (1, 4) else 0)
        else:
            return s, False
        return (x % 100000, h), True
    return Q._step(kind, s, role, p, rng)

class SealedWorld25(GenericEnvironment):
    capabilities = {"inspect": True, "observe": True, "execute": True, "reset": True, "snapshot": True, "restore": True}
    def __init__(self, spec):
        self.spec = dict(spec); self.kind = spec["kind"]; self.params = dict(spec.get("params", {}))
        self._initial = tuple(spec["initial"]); self._observe_n = int(spec["observe_n"])
        self._labels, self._role_by_label = _labels(spec)
        self._rng = random.Random(spec["seed"] * 7919 + 29)
    def initial(self): return self._initial
    def labels(self): return list(self._labels)
    def try_step(self, state, label):
        role = self._role_by_label.get(label)
        if role is None: return tuple(state), False
        nxt, ok = _step25(self.kind, tuple(state), role, self.params, self._rng)
        return (tuple(state), False) if not ok else (tuple(nxt), True)
    def reward(self, state): return 0
    def terminated(self, state): return False
    def invariants(self, state): return ()
    def observe_state(self, state): return tuple(state[:self._observe_n])
    def metadata(self): return {"capabilities": dict(self.capabilities), "n_labels": len(self._labels)}

def make_world(eid):
    for s in SPECS:
        if s["id"] == eid: return SealedWorld25(dict(s))
    raise KeyError(eid)

def get_spec(eid):
    for s in SPECS:
        if s["id"] == eid: return dict(s)
    raise KeyError(eid)

def manifest():
    from collections import Counter
    return {"benchmark": "phase25_sealed_100", "environment_count": len(SPECS),
            "categories": dict(Counter(s["category"] for s in SPECS)),
            "levels": {str(lv): sum(1 for s in SPECS if s["level"] == lv) for lv in range(1, 6)},
            "scopes": {"hidden": sum(1 for s in SPECS if s["hidden_scope"]),
                       "control": sum(1 for s in SPECS if s["control"]),
                       "ambiguous": sum(1 for s in SPECS if s["ambiguous"])},
            "splits": {sp: sum(1 for s in SPECS if s["split"] == sp) for sp in ("dev", "holdout")},
            "environments": [{"id": s["id"], "kind": s["kind"], "category": s["category"], "level": s["level"],
                              "split": s["split"], "hidden_scope": s["hidden_scope"], "control": s["control"],
                              "ambiguous": s["ambiguous"], "observe_n": s["observe_n"],
                              "n_full": len(s["initial"]), "action_ids": _labels(s)[0], "seed": s["seed"]}
                             for s in SPECS]}
