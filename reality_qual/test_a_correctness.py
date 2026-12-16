"""Test A: independent transition-semantics differential checks.

Ground truth is a Python reference transition implementation written here, not
SafeDecisions' own ReferenceExecutor. Each generated IR belongs to a class whose
semantics are simple enough to implement independently.
"""
import json, math, random, sys, time
from common import Driver, save, stats, wilson, pct, SEED

TOL = 1e-10


class RefError(Exception):
    pass


def eq_val(a, b):
    if type(a) is bool or type(b) is bool:
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, int) and isinstance(b, int):
            return a == b
        return math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-12)
    return a == b


def eq_state(a, b):
    return len(a) == len(b) and all(eq_val(x, y) for x, y in zip(a, b))


def check_step(got, exp):
    """Return list of mismatch tags between emitted step and reference step."""
    bad = []
    if not eq_state(got.get("state", []), exp["state"]):
        bad.append("state")
    if got.get("reward") is None or not eq_val(got["reward"], exp["reward"]):
        bad.append("reward")
    if got.get("terminated") != exp["terminated"]:
        bad.append("terminated")
    gi = got.get("invariants", [])
    ei = exp.get("invariants", [])
    if len(gi) != len(ei) or any(n1 != n2 or bool(v1) != bool(v2) for (n1, v1), (n2, v2) in zip(gi, ei)):
        bad.append("invariants")
    return bad


class Template:
    name = ""
    def __init__(self, cfg, rng):
        self.cfg = cfg
        self.rng = rng

    def spec(self): raise NotImplementedError
    def initial(self): raise NotImplementedError
    def labels(self): raise NotImplementedError
    def step(self, state, label): raise NotImplementedError


class Chain(Template):
    name = "chain_arith"
    def __init__(self, cfg, rng):
        super().__init__(cfg, rng)
        self.k = cfg["k"]
        self.names = [f"n{i}" for i in range(self.k)]
    def spec(self):
        N = self.names
        return {
            "name": f"rq_chain_{self.k}", "version": 1,
            "types": {"Node": N},
            "variables": [
                {"name": "a", "kind": "state", "type": "int", "entity": "Node", "default": 1, "min": 0, "max": 1000},
                {"name": "b", "kind": "state", "type": "int", "entity": "Node", "default": 2, "min": 0, "max": 1000},
                {"name": "d", "kind": "derived", "type": "int", "entity": "Node", "default": 0},
                {"name": "e", "kind": "derived", "type": "int", "entity": "Node", "default": 0},
            ],
            "rules": [
                {"target": "d", "foreach": "Node", "expr": "a(?x) + 2 * b(?x)"},
                {"target": "e", "foreach": "Node", "expr": "d(?x) - a(?x)"},
            ],
            "actions": [
                {"name": "add", "params": [{"name": "s", "type": "Node"}, {"name": "n", "type": "int", "min": 1, "max": 3}],
                 "pre": ["a(?s) + ?n <= 1000"], "effects": [
                     {"target": "a", "index": "?s", "value": "a(?s) + ?n"},
                     {"target": "b", "index": "?s", "value": "b(?s) + 1"}]},
            ],
            "invariants": ["a(n0) >= 0 && e(n0) == 2 * b(n0)"],
            "terminations": ["a(n0) >= 1000"],
            "reward": "a(n0) + b(n0)",
        }
    def initial(self):
        k = self.k
        return [1] * k + [2] * k + [1 + 4] * k + [4] * k
    def labels(self):
        return [f"add({x},{n})" for x in self.names for n in (1, 2, 3)]
    def step(self, s, label):
        inside = label[len("add("):-1]
        obj, n = inside.split(",")
        n = int(n); i = self.names.index(obj); k = self.k
        a = s[:k]; b = s[k:2*k]
        if a[i] + n > 1000:
            raise RefError("ActionRejected")
        na = a[:]; nb = b[:]
        na[i] = a[i] + n
        nb[i] = b[i] + 1
        d = [na[j] + 2 * nb[j] for j in range(k)]
        e = [d[j] - na[j] for j in range(k)]
        ns = na + nb + d + e
        return dict(state=ns, reward=na[0] + nb[0], terminated=na[0] >= 1000,
                    invariants=[("invariant[0]", na[0] >= 0 and e[0] == 2 * nb[0])])


class Aggregate(Template):
    name = "aggregate_real"
    def __init__(self, cfg, rng):
        super().__init__(cfg, rng)
        self.k = cfg["k"]
        self.names = [f"s{i}" for i in range(self.k)]
    def spec(self):
        return {
            "name": f"rq_agg_{self.k}", "version": 1,
            "types": {"Service": self.names},
            "variables": [
                {"name": "load", "kind": "state", "type": "real", "entity": "Service", "default": 1.0, "min": 0.0, "max": 50.0},
                {"name": "cap", "kind": "state", "type": "real", "entity": "Service", "default": 4.0, "min": 1.0, "max": 20.0},
                {"name": "total_load", "kind": "derived", "type": "real", "default": 0.0},
                {"name": "total_cap", "kind": "derived", "type": "real", "default": 0.0},
                {"name": "util", "kind": "derived", "type": "real", "default": 0.0},
                {"name": "healthy", "kind": "derived", "type": "bool", "default": False},
            ],
            "rules": [
                {"target": "total_load", "expr": "sum(?s in Service, load(?s))"},
                {"target": "total_cap", "expr": "sum(?s in Service, cap(?s))"},
                {"target": "util", "expr": "total_load / total_cap"},
                {"target": "healthy", "expr": "util <= 0.9"},
            ],
            "actions": [
                {"name": "load", "params": [{"name": "s", "type": "Service"}, {"name": "n", "type": "int", "min": 0, "max": 8}],
                 "effects": [{"target": "load", "index": "?s", "value": "?n"}]},
                {"name": "cap", "params": [{"name": "s", "type": "Service"}, {"name": "n", "type": "int", "min": 1, "max": 8}],
                 "effects": [{"target": "cap", "index": "?s", "value": "?n"}]},
            ],
            "invariants": ["total_load >= 0.0", "total_cap >= 1.0"],
            "terminations": ["total_load > 100.0"],
            "reward": "total_load - 0.1 * total_cap",
        }
    def initial(self):
        k = self.k
        tl = float(k); tc = float(4 * k); u = tl / tc
        return [1.0] * k + [4.0] * k + [tl, tc, u, u <= 0.9]
    def labels(self):
        return [f"load({x},{n})" for x in self.names for n in range(0, 9)] + [f"cap({x},{n})" for x in self.names for n in range(1, 9)]
    def step(self, s, label):
        k = self.k
        load = s[:k]; cap = s[k:2*k]
        name, rest = label.split("("); args = rest[:-1].split(",")
        obj, n = args[0], int(args[1]); i = self.names.index(obj)
        nl = load[:]; nc = cap[:]
        if name == "load":
            nl[i] = float(n)
        else:
            nc[i] = float(n)
        tl = sum(nl); tc = sum(nc); u = tl / tc
        ns = nl + nc + [tl, tc, u, u <= 0.9]
        return dict(state=ns, reward=tl - 0.1 * tc, terminated=tl > 100.0,
                    invariants=[("invariant[0]", tl >= 0.0), ("invariant[1]", tc >= 1.0)])


class Swap(Template):
    name = "simultaneous_update"
    def spec(self):
        return {
            "name": "rq_swap", "version": 1,
            "variables": [
                {"name": "x", "kind": "state", "type": "int", "default": 1, "min": 0, "max": 100},
                {"name": "y", "kind": "state", "type": "int", "default": 2, "min": 0, "max": 100},
                {"name": "z", "kind": "derived", "type": "int", "default": 0},
                {"name": "pos", "kind": "derived", "type": "bool", "default": False},
            ],
            "rules": [
                {"target": "z", "expr": "x * 10 + y"},
                {"target": "pos", "expr": "z >= 0"},
            ],
            "actions": [
                {"name": "swap", "effects": [{"target": "x", "value": "y"}, {"target": "y", "value": "x"}]},
                {"name": "incx", "pre": ["x < 50"], "effects": [{"target": "x", "value": "x + 1"}]},
                {"name": "incy", "pre": ["y < 50"], "effects": [{"target": "y", "value": "y + 2"}]},
            ],
            "invariants": ["x >= 0 && y >= 0"],
            "reward": "z - x",
        }
    def initial(self): return [1, 2, 12, True]
    def labels(self): return ["swap", "incx", "incy"]
    def step(self, s, label):
        x, y = s[0], s[1]
        if label == "swap": nx, ny = y, x
        elif label == "incx":
            if x >= 50: raise RefError("ActionRejected")
            nx, ny = x + 1, y
        elif label == "incy":
            if y >= 50: raise RefError("ActionRejected")
            nx, ny = x, y + 2
        else: raise ValueError(label)
        z = nx * 10 + ny
        return dict(state=[nx, ny, z, z >= 0], reward=z - nx, terminated=False,
                    invariants=[("invariant[0]", nx >= 0 and ny >= 0)])


class Guarded(Template):
    name = "preconditions_permissions"
    def spec(self):
        return {
            "name": "rq_guarded", "version": 1,
            "variables": [
                {"name": "perm", "kind": "state", "type": "bool", "default": True},
                {"name": "locked", "kind": "state", "type": "bool", "default": False},
                {"name": "door", "kind": "state", "type": "bool", "default": False},
                {"name": "tries", "kind": "state", "type": "int", "default": 0, "min": 0, "max": 10},
                {"name": "ok", "kind": "derived", "type": "bool", "default": False},
            ],
            "rules": [{"target": "ok", "expr": "!locked || perm"}],
            "actions": [
                {"name": "open", "requires": ["perm"], "pre": ["!door && !locked"], "effects": [{"target": "door", "value": "true"}]},
                {"name": "breakin", "pre": ["!door"], "effects": [{"target": "door", "value": "true"}, {"target": "locked", "value": "true"}, {"target": "tries", "value": "tries + 1"}]},
                {"name": "unlock", "requires": ["perm"], "pre": ["locked"], "effects": [{"target": "locked", "value": "false"}]},
                {"name": "relock", "requires": ["perm"], "pre": ["!locked"], "effects": [{"target": "locked", "value": "true"}]},
                {"name": "revoke", "effects": [{"target": "perm", "value": "false"}]},
                {"name": "grant", "effects": [{"target": "perm", "value": "true"}]},
            ],
            "invariants": ["tries <= 3"],
            "terminations": ["door && !locked"],
            "reward": "if door then 1.0 else 0.0",
        }
    def initial(self): return [True, False, False, 0, True]
    def labels(self): return ["open", "breakin", "unlock", "relock", "revoke", "grant"]
    def step(self, s, label):
        perm, locked, door, tries, _ = s
        if label == "open":
            if not perm or door or locked: raise RefError("ActionRejected")
            perm, locked, door, tries = perm, locked, True, tries
        elif label == "breakin":
            if door: raise RefError("ActionRejected")
            perm, locked, door, tries = perm, True, True, tries + 1
        elif label == "unlock":
            if not perm or not locked: raise RefError("ActionRejected")
            locked = False
        elif label == "relock":
            if not perm or locked: raise RefError("ActionRejected")
            locked = True
        elif label == "revoke": perm = False
        elif label == "grant": perm = True
        else: raise ValueError(label)
        ns = [perm, locked, door, tries, (not locked) or perm]
        return dict(state=ns, reward=1.0 if door else 0.0, terminated=door and not locked,
                    invariants=[("invariant[0]", tries <= 3)])


class Deep(Template):
    name = "deep_dependency_chain"
    def __init__(self, cfg, rng):
        super().__init__(cfg, rng)
        self.L = cfg["L"]
    def spec(self):
        vars_ = [{"name": "x", "kind": "state", "type": "int", "default": 0, "min": 0},
                 {"name": "y", "kind": "state", "type": "int", "default": 1, "min": 0}]
        rules = []
        for i in range(1, self.L + 1):
            vars_.append({"name": f"d{i}", "kind": "derived", "type": "int", "default": 0})
            prev = "x + y" if i == 1 else f"d{i-1} + 1"
            rules.append({"target": f"d{i}", "expr": prev})
        return {
            "name": f"rq_deep_{self.L}", "version": 1, "variables": vars_, "rules": rules,
            "actions": [{"name": "step", "pre": ["x < 100000"], "effects": [
                {"target": "x", "value": "x + 1"}, {"target": "y", "value": "y + 1"}]}],
            "invariants": ["x >= 0 && y >= 1"],
            "reward": f"d{self.L} - x",
        }
    def initial(self):
        vals = [0, 1]; cur = 1
        for _ in range(self.L):
            vals.append(cur); cur += 1
        return vals
    def labels(self): return ["step"]
    def step(self, s, label):
        x, y = s[0], s[1]
        if x >= 100000: raise RefError("ActionRejected")
        x += 1; y += 1
        vals = [x, y]; cur = x + y
        for _ in range(self.L):
            vals.append(cur); cur += 1
        return dict(state=vals, reward=vals[-1] - x, terminated=False,
                    invariants=[("invariant[0]", x >= 0 and y >= 1)])


class RealArith(Template):
    name = "real_functions"
    def spec(self):
        return {
            "name": "rq_real", "version": 1,
            "variables": [
                {"name": "a", "kind": "state", "type": "real", "default": 1.5, "min": 0.0, "max": 1000.0},
                {"name": "b", "kind": "state", "type": "real", "default": 2.0, "min": 0.0, "max": 1000.0},
                {"name": "c", "kind": "derived", "type": "real", "default": 0.0},
                {"name": "d", "kind": "derived", "type": "real", "default": 0.0},
                {"name": "small", "kind": "derived", "type": "bool", "default": False},
            ],
            "rules": [
                {"target": "c", "expr": "abs(a - b) / (a + 10.0)"},
                {"target": "d", "expr": "sqrt(a + 10.0) + min(a, b)"},
                {"target": "small", "expr": "c <= 1.0"},
            ],
            "actions": [
                {"name": "bump", "params": [{"name": "n", "type": "int", "min": -2, "max": 2}],
                 "pre": ["a + ?n >= 0.0"], "effects": [{"target": "a", "value": "a + ?n"}, {"target": "b", "value": "b + 1.0"}]},
            ],
            "invariants": ["a >= 0.0 && b >= 0.0"], "reward": "c + d",
        }
    def initial(self):
        a, b = 1.5, 2.0; c = abs(a - b) / (a + 10.0); d = math.sqrt(a + 10.0) + min(a, b)
        return [a, b, c, d, c <= 1.0]
    def labels(self): return [f"bump({n})" for n in range(-2, 3)]
    def step(self, s, label):
        n = int(label[5:-1]); a, b = s[0], s[1]
        if a + n < 0: raise RefError("ActionRejected")
        a = a + n; b = b + 1.0
        c = abs(a - b) / (a + 10.0); d = math.sqrt(a + 10.0) + min(a, b)
        return dict(state=[a, b, c, d, c <= 1.0], reward=c + d, terminated=False,
                    invariants=[("invariant[0]", a >= 0.0 and b >= 0.0)])


class BoolLogic(Template):
    name = "boolean_semantics"
    def spec(self):
        return {
            "name": "rq_bool", "version": 1,
            "variables": [
                {"name": "p", "kind": "state", "type": "bool", "default": False},
                {"name": "q", "kind": "state", "type": "bool", "default": True},
                {"name": "r", "kind": "derived", "type": "bool", "default": False},
                {"name": "s", "kind": "derived", "type": "bool", "default": False},
                {"name": "t", "kind": "derived", "type": "bool", "default": False},
            ],
            "rules": [
                {"target": "r", "expr": "p || q"},
                {"target": "s", "expr": "p => q"},
                {"target": "t", "expr": "!(p && q)"},
            ],
            "actions": [
                {"name": "toggle_p", "effects": [{"target": "p", "value": "!p"}]},
                {"name": "toggle_q", "effects": [{"target": "q", "value": "!q"}]},
                {"name": "both", "effects": [{"target": "p", "value": "!p"}, {"target": "q", "value": "!q"}]},
            ],
            "invariants": ["r || !r"], "reward": "if r then 1.0 else 0.0",
        }
    def initial(self): return [False, True, True, True, False]
    def labels(self): return ["toggle_p", "toggle_q", "both"]
    def step(self, s, label):
        p, q = s[0], s[1]
        if label in ("toggle_p", "both"): p = not p
        if label in ("toggle_q", "both"): q = not q
        r = p or q; ss = (not p) or q; t = not (p and q)
        return dict(state=[p, q, r, ss, t], reward=1.0 if r else 0.0, terminated=False,
                    invariants=[("invariant[0]", r or not r)])


class CountEntities(Template):
    name = "count_forall_exists"
    def __init__(self, cfg, rng):
        super().__init__(cfg, rng)
        self.k = cfg["k"]
        self.names = [f"u{i}" for i in range(self.k)]
    def spec(self):
        return {
            "name": f"rq_count_{self.k}", "version": 1,
            "types": {"User": self.names},
            "variables": [
                {"name": "active", "kind": "state", "type": "bool", "entity": "User", "default": False},
                {"name": "score", "kind": "state", "type": "int", "entity": "User", "default": 0, "min": 0},
                {"name": "healthy_count", "kind": "derived", "type": "int", "default": 0},
                {"name": "total_score", "kind": "derived", "type": "int", "default": 0},
                {"name": "all_active", "kind": "derived", "type": "bool", "default": False},
                {"name": "any_active", "kind": "derived", "type": "bool", "default": False},
            ],
            "rules": [
                {"target": "healthy_count", "expr": "count(?u in User, active(?u))"},
                {"target": "total_score", "expr": "sum(?u in User, score(?u))"},
                {"target": "all_active", "expr": "forall(?u in User, active(?u))"},
                {"target": "any_active", "expr": "exists(?u in User, active(?u))"},
            ],
            "actions": [
                {"name": "on", "params": [{"name": "u", "type": "User"}], "pre": ["!active(?u)"],
                 "effects": [{"target": "active", "index": "?u", "value": "true"}, {"target": "score", "index": "?u", "value": "score(?u) + 5"}]},
                {"name": "off", "params": [{"name": "u", "type": "User"}], "pre": ["active(?u)"],
                 "effects": [{"target": "active", "index": "?u", "value": "false"}]},
            ],
            "invariants": ["total_score >= 0"], "terminations": ["all_active"], "reward": "healthy_count",
        }
    def initial(self):
        k = self.k
        return [False] * k + [0] * k + [0, 0, False, False]
    def labels(self): return [f"on({x})" for x in self.names] + [f"off({x})" for x in self.names]
    def step(self, s, label):
        k = self.k; act = s[:k]; sc = s[k:2*k]
        name, rest = label.split("("); obj = rest[:-1]; i = self.names.index(obj)
        na, ns = act[:], sc[:]
        if name == "on":
            if act[i]: raise RefError("ActionRejected")
            na[i] = True; ns[i] = sc[i] + 5
        else:
            if not act[i]: raise RefError("ActionRejected")
            na[i] = False
        hc = sum(1 for v in na if v); ts = sum(ns); aa = all(na); an = any(na)
        return dict(state=na + ns + [hc, ts, aa, an], reward=hc, terminated=aa,
                    invariants=[("invariant[0]", ts >= 0)])


TEMPLATES = [Chain, Aggregate, Swap, Guarded, Deep, RealArith, BoolLogic, CountEntities]


def gen_cfg(cls, seed):
    rng = random.Random(seed)
    if cls in (Chain, Aggregate, CountEntities):
        return {"k": rng.randint(3, 6)}
    if cls is Deep:
        return {"L": rng.choice([12, 20, 32])}
    return {}


def run_one(drv, tmpl, rng, steps, stats_obj):
    spec = tmpl.spec()
    labels = tmpl.labels()
    # Build a valid, non-terminating reference trajectory.
    state = tmpl.initial()
    traj = []
    for _ in range(steps):
        candidates = []
        for lab in labels:
            try:
                ex = tmpl.step(state, lab)
            except RefError:
                continue
            if not ex["terminated"]:
                candidates.append((lab, ex))
        if not candidates:
            break
        lab, ex = rng.choice(candidates)
        traj.append(lab); state = ex["state"]
    if not traj:
        return
    got_inc = drv.request({"op": "run", "domain": spec, "trajectory": traj, "engine": "incremental"})
    got_ref = drv.request({"op": "run", "domain": spec, "trajectory": traj, "engine": "reference"})
    # Independent replay.
    state = tmpl.initial()
    exp_steps = []
    for lab in traj:
        ex = tmpl.step(state, lab); exp_steps.append(ex); state = ex["state"]
    for engine, got in (("incremental", got_inc), ("reference", got_ref)):
        stats_obj[engine]["runs"] += 1
        if not got.get("ok"):
            stats_obj[engine]["runtime_errors"] += 1
            stats_obj["failures"].append(dict(template=tmpl.name, engine=engine, kind="runtime_error",
                                              error=got.get("error"), at=got.get("at"), n=len(traj)))
            continue
        gs = got["steps"]
        if len(gs) != len(exp_steps):
            stats_obj[engine]["length_mismatch"] += 1
            stats_obj["failures"].append(dict(template=tmpl.name, engine=engine, kind="length",
                                              got=len(gs), exp=len(exp_steps)))
            continue
        for i, (g, e) in enumerate(zip(gs, exp_steps)):
            stats_obj[engine]["transitions"] += 1
            bad = check_step(g, e)
            if bad:
                stats_obj[engine]["mismatches"] += 1
                if len(stats_obj["failures"]) < 30:
                    stats_obj["failures"].append(dict(template=tmpl.name, engine=engine, kind="mismatch",
                                                      step=i, tags=bad, action=traj[i],
                                                      got_state=g.get("state"), exp_state=e["state"],
                                                      got_reward=g.get("reward"), exp_reward=e["reward"]))
                break
            else:
                stats_obj[engine]["matched"] += 1


def edge_tests(drv):
    out = {}
    # Checked integer overflow, division-by-zero, bounds, unknown action, hash determinism.
    base = {
        "name": "rq_edge", "version": 1,
        "variables": [
            {"name": "big", "kind": "state", "type": "int", "default": 9223372036854775800},
            {"name": "den", "kind": "state", "type": "int", "default": 2, "min": 0, "max": 5},
            {"name": "q", "kind": "derived", "type": "real", "default": 0.0},
        ],
        "rules": [{"target": "q", "expr": "if den != 0 then 10.0 / den else 0.0"}],
        "actions": [
            {"name": "addbig", "effects": [{"target": "big", "value": "big + 10"}]},
            {"name": "zero", "effects": [{"target": "den", "value": "0"}]},
            {"name": "badbound", "effects": [{"target": "den", "value": "9"}]},
        ],
    }
    out["overflow"] = drv.request({"op": "run", "domain": base, "trajectory": ["addbig"], "engine": "incremental"})
    out["overshoot_bound"] = drv.request({"op": "run", "domain": base, "trajectory": ["badbound"], "engine": "incremental"})
    out["unknown_action"] = drv.request({"op": "run", "domain": base, "trajectory": ["does_not_exist"], "engine": "incremental"})
    out["determinism_a"] = drv.request({"op": "run", "domain": base, "trajectory": ["zero"], "engine": "incremental"})
    out["determinism_b"] = drv.request({"op": "run", "domain": base, "trajectory": ["zero"], "engine": "incremental"})
    divzero = {
        "name": "rq_divzero", "version": 1,
        "variables": [
            {"name": "den", "kind": "state", "type": "int", "default": 2, "min": 0, "max": 5},
            {"name": "q", "kind": "derived", "type": "real", "default": 0.0},
        ],
        "rules": [{"target": "q", "expr": "10.0 / den"}],
        "actions": [{"name": "zero", "effects": [{"target": "den", "value": "0"}]}],
    }
    out["division_by_zero"] = drv.request({"op": "run", "domain": divzero, "trajectory": ["zero"], "engine": "incremental"})
    bad_derived_write = {
        "name": "rq_badwrite", "version": 1,
        "variables": [
            {"name": "q", "kind": "derived", "type": "real", "default": 0.0},
        ],
        "rules": [{"target": "q", "expr": "1.0"}],
        "actions": [{"name": "write", "effects": [{"target": "q", "value": "2.0"}]}],
    }
    out["derived_write_compile"] = drv.request({"op": "run", "domain": bad_derived_write, "trajectory": ["write"], "engine": "incremental"})
    return out


def main(quick=False):
    rng = random.Random(SEED)
    drv = Driver()
    stats_obj = {e: dict(runs=0, transitions=0, matched=0, mismatches=0,
                         runtime_errors=0, length_mismatch=0) for e in ("incremental", "reference")}
    stats_obj["failures"] = []
    stats_obj["rejections_checked"] = 0
    stats_obj["rejection_mismatches"] = 0
    t0 = time.perf_counter()
    configs = 3 if quick else 10
    trajectories = 4 if quick else 12
    steps = 50 if quick else 100
    try:
        for cls in TEMPLATES:
            for ci in range(configs):
                seed = SEED + hash((cls.name, ci)) % 100000
                # Use a stable per-template seed independent of Python's hash randomisation.
                seed = SEED + (sum(ord(c) for c in cls.name) * 1009) + ci
                cfg = gen_cfg(cls, seed)
                for ti in range(trajectories):
                    rng = random.Random(seed * 1000 + ti)
                    tmpl = cls(cfg, rng)
                    run_one(drv, tmpl, rng, steps, stats_obj)
        # Explicit rejection-path checks (invalid action must fail identically in both engines).
        for cls in TEMPLATES:
            cfg = gen_cfg(cls, SEED)
            rng = random.Random(SEED)
            tmpl = cls(cfg, rng)
            labels = tmpl.labels()
            st = tmpl.initial()
            tried = 0
            for lab in labels:
                try:
                    tmpl.step(st, lab)
                except RefError:
                    got_i = drv.request({"op": "run", "domain": tmpl.spec(), "trajectory": [lab], "engine": "incremental"})
                    got_r = drv.request({"op": "run", "domain": tmpl.spec(), "trajectory": [lab], "engine": "reference"})
                    stats_obj["rejections_checked"] += 1
                    if got_i.get("ok") or got_r.get("ok") or got_i.get("stage") != "step" or got_r.get("stage") != "step":
                        stats_obj["rejection_mismatches"] += 1
                        stats_obj["failures"].append(dict(template=cls.name, kind="rejection", action=lab,
                                                          incremental=got_i.get("error"), reference=got_r.get("error")))
                    tried += 1
                    if tried >= 2:
                        break
        stats_obj["edge_cases"] = edge_tests(drv)
    finally:
        drv.close()
    stats_obj["wall_seconds"] = time.perf_counter() - t0
    inc = stats_obj["incremental"]; ref = stats_obj["reference"]
    stats_obj["summary"] = {
        "incremental_accuracy_pct": pct(inc["matched"], inc["transitions"]),
        "reference_accuracy_pct": pct(ref["matched"], ref["transitions"]),
        "total_comparisons": inc["transitions"] + ref["transitions"],
        "zero_mismatch": inc["mismatches"] == 0 and ref["mismatches"] == 0 and inc["runtime_errors"] == 0 and ref["runtime_errors"] == 0,
        "transition_100k_target_met": (inc["transitions"] + ref["transitions"]) >= 100000,
    }
    save("test_a_correctness.json", stats_obj)
    print(json.dumps(stats_obj["summary"], indent=1))
    print("failures:", len(stats_obj["failures"]), "rejections:", stats_obj["rejections_checked"], "rej_mismatch:", stats_obj["rejection_mismatches"])
    return stats_obj


if __name__ == "__main__":
    main("--quick" in sys.argv)
