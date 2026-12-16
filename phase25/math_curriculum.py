"""Separate mathematical-adapter curriculum: 100 affine difference training envs,
20 heldout (15 unseen-parameter affine +5 changed-semantics nonlinear same-schema)."""
from __future__ import annotations
import copy, json, random
from phase25 import sealed_worlds25 as S

def _spec(i, prefix, split, kind="math_affine2"):
    rng = random.Random(730000 + i * 97 + sum(ord(c) for c in prefix))
    roles = ["impulse", "kick", "reset"]
    if kind == "math_misleading":
        maps = {}; params = {"maps": maps, "nonlinear": True}
    else:
        maps = {}
        for ri, role in enumerate(roles):
            m = S.STABLE_MAPS[(i + ri * 3) % len(S.STABLE_MAPS)]
            maps[role] = (m[0], m[1], (i + ri) % 7 - 3, m[2], m[3], (i * 3 + ri) % 7 - 3)
        params = {"maps": maps}
    init = (i % 5 - 2, (i // 3) % 5 - 2)
    return {"suite": "math_curriculum", "id": f"{prefix}_{i}", "kind": kind,
            "category": "mathematical_dynamic" if kind == "math_affine2" else "changed_semantics",
            "level": 2 if kind == "math_affine2" else 4, "split": split,
            "roles": list(roles), "initial": tuple(init), "observe_n": 2, "params": params,
            "hidden_scope": False, "control": True, "ambiguous": False,
            "seed": 990000 + i * 101 + sum(ord(c) for c in prefix)}

def training_specs(n=100):
    return [_spec(i, "mathcur_train", "train") for i in range(n)]

def holdout_specs():
    out = [_spec(100 + i, "mathcur_eval", "holdout") for i in range(15)]
    out += [_spec(200 + i, "mathcur_eval", "holdout", kind="math_misleading") for i in range(5)]
    return out

def manifest():
    tr = training_specs(); ho = holdout_specs()
    return {"training_count": len(tr), "holdout_count": len(ho), "checkpoints": [0, 10, 25, 50, 100],
            "training_kind": "math_affine2", "holdout_affine": 15, "holdout_changed_semantics": 5,
            "identical_specs": 0}
