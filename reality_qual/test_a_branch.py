"""Test A (continuation): branch isolation, hash chaining and counterfactual snapshots."""
import json, random
from common import Driver, save, pct, SEED
from test_a_correctness import eq_state

SPEC = {
    "name": "rq_branch", "version": 1,
    "variables": [
        {"name": "x", "kind": "state", "type": "int", "default": 0, "min": 0},
        {"name": "y", "kind": "state", "type": "int", "default": 0, "min": 0},
        {"name": "s", "kind": "derived", "type": "int", "default": 0},
    ],
    "rules": [{"target": "s", "expr": "x + 2 * y"}],
    "actions": [
        {"name": "incx", "effects": [{"target": "x", "value": "x + 1"}]},
        {"name": "incy", "effects": [{"target": "y", "value": "y + 1"}]},
        {"name": "swap", "effects": [{"target": "x", "value": "y"}, {"target": "y", "value": "x"}]},
        {"name": "both", "effects": [{"target": "x", "value": "x + 1"}, {"target": "y", "value": "y + 2"}]},
    ],
    "invariants": ["x >= 0 && y >= 0"], "reward": "s",
}


def apply(state, label):
    x, y = state[0], state[1]
    if label == "incx": x += 1
    elif label == "incy": y += 1
    elif label == "swap": x, y = y, x
    elif label == "both": x += 1; y += 2
    else: raise ValueError(label)
    return [x, y, x + 2 * y]


def expected_trace(initial, actions):
    st = list(initial); out = []
    for a in actions:
        st = apply(st, a); out.append(st)
    return out


def main():
    rng = random.Random(SEED)
    drv = Driver(); res = dict(cases=0, prefix_steps=0, branch_steps=0, state_mismatches=0,
                               isolation_failures=0, hash_chain_failures=0, failures=[])
    labels = ["incx", "incy", "swap", "both"]
    initial = [0, 0, 0]
    try:
        for case in range(80):
            prefix = [rng.choice(labels) for _ in range(rng.randint(0, 8))]
            root = [0, 0, 0]
            for a in prefix: root = apply(root, a)
            alts = [[rng.choice(labels) for _ in range(rng.randint(1, 10))] for _ in range(rng.randint(2, 12))]
            got = drv.request({"op": "branch", "domain": SPEC, "prefix": prefix, "alternatives": alts})
            res["cases"] += 1
            if not got.get("ok"):
                res["failures"].append(dict(case=case, error=got)); continue
            if not eq_state(got["initial"], initial):
                res["state_mismatches"] += 1; res["failures"].append(dict(case=case, kind="initial"))
            # Prefix trace and hash chaining.
            exp_prefix = expected_trace(initial, prefix)
            prev_hash = None
            for i, (g, e) in enumerate(zip(got["prefix"], exp_prefix)):
                res["prefix_steps"] += 1
                if not eq_state(g["state"], e):
                    res["state_mismatches"] += 1; res["failures"].append(dict(case=case, kind="prefix", at=i))
                if prev_hash is not None and g["before"] != prev_hash:
                    res["hash_chain_failures"] += 1
                if g["after"] != g["before"]:
                    pass
                prev_hash = g["after"]
            if got["root_before_fork"] != got["root_after_forks"]:
                res["isolation_failures"] += 1; res["failures"].append(dict(case=case, kind="root_mutated"))
            if prefix and got["root_after_forks"] != got["prefix"][-1]["state"]:
                res["isolation_failures"] += 1; res["failures"].append(dict(case=case, kind="root_state_drift"))
            # Each branch starts from root and evolves independently.
            for bi, (alt, branch) in enumerate(zip(alts, got["alternatives"])):
                if not branch.get("ok"):
                    res["failures"].append(dict(case=case, branch=bi, error=branch)); continue
                exp = expected_trace(root, alt)
                if len(branch["steps"]) != len(exp):
                    res["state_mismatches"] += 1; res["failures"].append(dict(case=case, branch=bi, kind="length")); continue
                prev = None
                for i, (g, e) in enumerate(zip(branch["steps"], exp)):
                    res["branch_steps"] += 1
                    if not eq_state(g["state"], e):
                        res["state_mismatches"] += 1; res["failures"].append(dict(case=case, branch=bi, at=i))
                    if prev is not None and g["before"] != prev:
                        res["hash_chain_failures"] += 1
                    prev = g["after"]
                if branch["final"] != branch["steps"][-1]["state"]:
                    res["isolation_failures"] += 1
        # Deterministic equal-state hashes: two independent sessions produce the same hashes.
        a = drv.request({"op": "branch", "domain": SPEC, "prefix": ["incx", "incy"], "alternatives": [["both"], ["swap"]]})
        b = drv.request({"op": "branch", "domain": SPEC, "prefix": ["incx", "incy"], "alternatives": [["both"], ["swap"]]})
        res["deterministic_hash_match"] = a == b
        if not res["deterministic_hash_match"]:
            res["hash_chain_failures"] += 1
    finally:
        drv.close()
    res["total_steps"] = res["prefix_steps"] + res["branch_steps"]
    res["summary"] = dict(
        exact_state_match_pct=pct(res["total_steps"] - res["state_mismatches"], res["total_steps"]),
        snapshot_contamination=res["isolation_failures"],
        hash_chain_failures=res["hash_chain_failures"],
        zero_contamination=res["state_mismatches"] == 0 and res["isolation_failures"] == 0 and res["hash_chain_failures"] == 0 and not res["failures"],
    )
    save("test_a_branch.json", res)
    print(json.dumps(res["summary"], indent=1))
    print("failures", len(res["failures"]))


if __name__ == "__main__":
    main()
