"""Phase31 fresh seed suites + two structurally new mechanism families absent from Phase28 development."""
from __future__ import annotations
import hashlib, json, random
from pathlib import Path
from phase28.bench import worlds as W
from phase27.bench import worlds as W27

def tick31(w, z, u):
    if w.get("suite_new_family"):
        a = w["permutation"][u]; f = w["family"]; n, k, b, c, init = w["params"]; x, h, j = z
        if f == "token_ledger":
            if a == 0: h = (h + b) % n
            elif a == 1: h = (h - b) % n; j = 1 - j
            elif a == 2: h = 0
            else: h = (2 * h + c) % n; j = 0
            x = int((h + j) % k == 0)
            return (x, h, j)
        if f == "residue_gate":
            if a == 0:
                h = (h + c * j) % n
                j = 1 if h % b == 0 else j
            elif a == 1:
                j = 1 - j; h = (h + 1) % n
            elif a == 2:
                h = (h + k) % n; j = 0
            else:
                h = (h - 1) % n
            x = int(h >= k and (j == 1 or h % b == 0))
            return (x, h, j)
        raise ValueError(f)
    return W.tick(w, z, u)

def sig(w): return W.signature(w)

def _new_seed_worlds(seed, avoid):
    first = W.gen(seed); out = []; spare = None; si = 0
    for w in first:
        if sig(w) in avoid:
            if spare is None: spare = W.gen(seed + "-spare")
            while si < len(spare) and sig(spare[si]) in avoid: si += 1
            if si >= len(spare): raise RuntimeError("spare exhausted")
            w = spare[si]; si += 1
        if sig(w) in avoid: continue
        avoid.add(sig(w)); out.append(w)
    if len(out) != 420: raise RuntimeError(f"expected 420 got {len(out)}")
    return out

def _new_family_worlds(seed, count=20):
    out = []
    for f in ("token_ledger", "residue_gate"):
        for i in range(count):
            for attempt in range(500):
                key = W27.sha(W27.enc([seed, "newfam", f, i, attempt]))
                r = W27.rand(key)
                n = r.randint(9, 31); k = r.randint(2, min(7, (n - 1) // 2)); b = r.randint(2, 5); c = r.randint(1, 4)
                init = [0, r.randrange(n), r.randrange(2)]
                init[0] = int((init[1] + init[2]) % k == 0) if f == "token_ledger" else int(init[1] >= k and (init[2] == 1 or init[1] % b == 0))
                w = {"family": f, "params": [n, k, b, c, r.randint(1, 7)], "init": init, "permutation": r.sample(range(4), 4),
                     "level": 11, "tape": key, "suite_new_family": True}
                w["id"] = W27.sha(W27.enc([seed, "newfam", f, i, attempt, w["params"], w["init"], w["permutation"]]))[:20]
                out.append(w); break
    return out

def phase31_fresh_worlds(seed="phase31-action-verification-fresh-v1", avoid=None):
    if avoid is None:
        from phase30.experiment import historical_worlds, new_worlds as p30new
        avoid = historical_worlds() + p30new()
    avoid_sigs = {sig(w) for w in avoid}
    fresh = _new_seed_worlds(seed, set(avoid_sigs))
    families = _new_family_worlds(seed + "-families", 20)
    return fresh, families

def manifest(seed, fresh, families):
    from collections import Counter
    return {"schema": "phase31_fresh_manifest_v1", "seed": seed, "fresh_count": len(fresh), "fresh_families": dict(Counter(w["family"] for w in fresh)),
            "fresh_levels": dict(Counter(str(w["level"]) for w in fresh)), "fresh_ids": [w["id"] for w in fresh],
            "new_family_count": len(families), "new_family_names": ["token_ledger", "residue_gate"],
            "new_family_ids": [w["id"] for w in families], "new_family_manifest": {
                "token_ledger": "nonlinear hidden ledger h with bit j: actions add/subtract b, reset to 0, double+offset and reset bit; output threshold on (h+j) mod k; transitions have multiplication/reset/flag coupling unlike Phase28 families",
                "residue_gate": "hidden h/j with conditional j update on h mod b ==0, toggles/increments, additive k-step, decrement; output gate combines threshold h>=k with flag or residue; structurally new conditional-residue state machine"}}
