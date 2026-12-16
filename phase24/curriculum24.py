"""Separate curriculum environments for persistent-memory experiments.

These are NOT the sealed Phase24 benchmark. Training and held-out environments
are generated before evaluation with distinct ids/seeds/parameters; held-out
contains unseen parameters of familiar mechanisms plus unseen compositions.
"""
from __future__ import annotations
import json, random
from phase24 import sealed_worlds24 as Q

FAMILIAR = ["hidden_counter_bonus", "hidden_countdown", "hidden_delayed_pulse",
            "hidden_counter_gate", "hidden_mod", "hidden_flag_counter",
            "hidden_rare_threshold", "hidden_misleading_offset",
            "obs_counter", "obs_threshold"]
UNSEEN = ["hidden_composed_cf", "hidden_two_indep"]
ROLE_MAP = dict(Q._ROLE_MAP)
ROLE_MAP.update({"hidden_countdown": ["start", "tick", "reset"]})
LEVEL = {"hidden_counter_bonus": 2, "hidden_countdown": 3, "hidden_delayed_pulse": 2,
         "hidden_counter_gate": 3, "hidden_mod": 3, "hidden_flag_counter": 3,
         "hidden_rare_threshold": 3, "hidden_misleading_offset": 2,
         "obs_counter": 1, "obs_threshold": 1, "hidden_composed_cf": 2,
         "hidden_two_indep": 2}


def _make(kind, idx, split, prefix):
    base = Q._VARIANTS[kind][idx % 5]
    params = dict(base.get("params", {})); init = list(base["initial"])
    if kind == "hidden_counter_bonus":
        params = {"threshold": 2 + (idx % 4), "bonus": 1 + (idx % 2)}; init = [idx % 3, idx % 3]
    elif kind == "hidden_countdown":
        d = 2 + (idx % 4); g = 1 + (idx % 2)
        params = {"delay": d, "gain": g}
        pend = (idx % 3 == 0); tm = (1 + idx % 2) if pend else 0; init = [idx % 3, pend, tm]
    elif kind == "hidden_delayed_pulse":
        d = 1 + (idx % 4); g = 1 + (idx % 2); params = {"delay": d, "gain": g}
        pend = (idx % 4 == 0); tm = (1 + idx % min(d, 3)) if pend else 0; init = [idx % 2, pend, tm]
    elif kind == "hidden_counter_gate":
        params = {"threshold": 2 + (idx % 4), "gain": 1 + (idx % 2)}; init = [idx % 3, idx % 3]
    elif kind == "hidden_mod":
        m = 3 + (idx % 3); params = {"mod": m, "residue": (idx + 1) % m, "gain": 1 + (idx % 2)}
        init = [idx % 2, idx % m]
    elif kind == "hidden_flag_counter":
        params = {"threshold": 2 + (idx % 3), "gain": 1 + (idx % 2)}
        init = [idx % 3, bool(idx % 2 == 0), idx % 3]
    elif kind == "hidden_rare_threshold":
        params = {"threshold": 4 + (idx % 5), "gain": 1 + (idx % 2)}; init = [idx % 3, idx % 3]
    elif kind == "hidden_misleading_offset":
        k = 3 + (idx % 3); params = {"threshold": k, "gain": 1 + (idx % 2)}; init = [idx % 2, 1 + (idx % (k - 1))]
    elif kind == "obs_counter":
        params = {"cap": 5 + (idx % 6), "step": 1 + (idx % 2)}; init = [idx % params["cap"]]
    elif kind == "obs_threshold":
        k = 2 + (idx % 3); params = {"threshold": k, "gain": 1 + (idx % 2)}; init = [idx % 2, idx % k]
    elif kind == "hidden_composed_cf":
        k = 2 + (idx % 3); params = {"threshold": k, "gain": 1 + (idx % 2)}
        init = [idx % 2, idx % (k + 1), bool(idx % 2 == 0)]
    elif kind == "hidden_two_indep":
        params = {"ka": 2 + (idx % 3), "kb": 2 + ((idx // 2) % 3),
                  "gain": 1 + (idx % 2)}
        init = [idx % 2, idx % params["ka"], idx % params["kb"]]
    obs_n = len(init) if kind.startswith("obs_") else 1
    seed = 950000 + sum(ord(c) for c in prefix) * 7 + idx * 97 + sum(ord(c) for c in kind) * 3
    eid = f"{prefix}_{kind}_{idx}"
    spec = {"id": eid, "kind": kind, "category": kind, "level": LEVEL.get(kind, 3),
            "split": split, "roles": list(ROLE_MAP.get(kind, base.get("roles", ["start", "tick", "reset"]))),
            "initial": tuple(init), "observe_n": obs_n, "params": params,
            "hidden_scope": not kind.startswith("obs_"), "control": kind.startswith("obs_"),
            "ambiguous": False, "seed": seed}
    # sanity: same named role coverage and active observed mechanism
    assert spec["observe_n"] <= len(spec["initial"])
    return spec


def training_specs():
    out = []
    for kind in FAMILIAR:
        for i in range(10):
            out.append(_make(kind, i, "train", "cur24train"))
    # deterministic interleaving across kinds preserves curriculum variety
    out.sort(key=lambda s: (int(s["id"].rsplit("_", 1)[1]), s["kind"]))
    return out


def holdout_specs():
    out = []
    train_sigs = {json_sig(s) for s in training_specs()}
    for kind in FAMILIAR:
        chosen = None
        for idx in range(10, 80):
            cand = _make(kind, idx, "holdout", "cur24eval")
            if json_sig(cand) in train_sigs:
                p2 = dict(cand["params"])
                if "gain" in p2: p2["gain"] = 3
                elif "step" in p2: p2["step"] = 3
                cand["params"] = p2
            if json_sig(cand) not in train_sigs:
                chosen = cand; break
        assert chosen is not None, f"no distinct holdout for {kind}"
        out.append(chosen)
    for kind in UNSEEN:
        for j in range(5):
            out.append(_make(kind, 20 + j, "holdout", "cur24eval"))
    return out


def manifest():
    tr = training_specs(); ho = holdout_specs()
    tr_sig = {json_sig(s) for s in tr}; ho_sig = {json_sig(s) for s in ho}
    return {"training_count": len(tr), "holdout_count": len(ho),
            "identical_train_holdout_specs": len(tr_sig & ho_sig),
            "training_kinds": FAMILIAR, "unseen_holdout_kinds": UNSEEN,
            "checkpoints": [0, 10, 25, 50, 100]}


def json_sig(s):
    return (s["kind"], json.dumps(s["params"], sort_keys=True), tuple(s["initial"]), s["observe_n"])
