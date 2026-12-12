"""Phase 5 shared assignment/deployment/resource benchmark.

This is a deliberate, documented abstraction: workloads/services must be assigned to
slots/nodes subject to dependency order, slot capacity, and compatibility constraints.
The same representation is compiled to the product planner, CP-SAT, PDDL/Fast Downward,
and independent snapshot search. Database/Git/cross-system environments are not
implemented by this module.
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/phase5"
RAW = OUT / "raw"
SPECS = OUT / "specs"


def _match(feasible_edges, n, m):
    sys.setrecursionlimit(20000)
    """Independent bipartite matching oracle (Kuhn). Returns True if all jobs match."""
    match = [-1] * m
    def dfs(w, seen):
        for s in feasible_edges.get(w, []):
            if s in seen:
                continue
            seen.add(s)
            if match[s] == -1 or dfs(match[s], seen):
                match[s] = w
                return True
        return False
    for w in range(n):
        if not dfs(w, set()):
            return False
    return True


def make_task(tid, category, n, m, seed, blocked=(), dyn_event=None):
    rng = random.Random(seed)
    m = max(m, n + (1 if category == "dynamic" else 0))
    slots = [f"s{i}" for i in range(m)]
    workloads = [f"w{i}" for i in range(n)]
    all_edges = [(w, s) for w in range(n) for s in range(m)]
    if category in ("resource", "cross"):
        edges = []
        for w, s in all_edges:
            if rng.random() < 0.55:
                edges.append((w, s))
    else:
        edges = list(all_edges)
    # ensure each workload has at least one edge unless deliberately infeasible
    infeasible = False
    if category in ("resource", "cross") and rng.random() < 0.35:
        infeasible = True
        victim = rng.randrange(n)
        edges = [(w, s) for w, s in edges if w != victim]
    allowed = {w: [s for ww, s in edges if ww == w] for w in range(n)}
    deps = {w: [] for w in range(n)}
    if category in ("deploy", "cross"):
        for w in range(n):
            for p in range(max(0, w - 4), w):
                if rng.random() < 0.35:
                    deps[w].append(p)
    blocked = set(blocked)
    for s in blocked:
        for w in allowed:
            allowed[w] = [x for x in allowed[w] if x != s]
    feasible = _match(allowed, n, m)
    return {
        "id": tid, "category": category, "n": n, "m": m,
        "workloads": workloads, "slots": slots, "allowed": allowed,
        "deps": deps, "feasible": feasible, "seed": seed,
        "blocked": sorted(blocked),
        "difficulty": ("easy" if n <= 8 else "hard" if n <= 14 else
                       "very_hard" if n <= 20 else "extreme"),
        "dynamic_event": dyn_event,
    }


def build_tasks():
    dev = []
    sealed = []
    # 12 development tasks: 2 per implemented family + 4 mixed/scaling
    plans = [
        (("p5d_deploy_0", "deploy", 8, 4, 101, (), None), dev),
        (("p5d_deploy_1", "deploy", 12, 5, 102, (), None), dev),
        (("p5d_resource_0", "resource", 8, 4, 103, (), None), dev),
        (("p5d_resource_1", "resource", 12, 5, 104, (), None), dev),
        (("p5d_cross_0", "cross", 10, 5, 105, (), None), dev),
        (("p5d_cross_1", "cross", 14, 6, 106, (), None), dev),
        (("p5d_dynamic_0", "dynamic", 10, 5, 107, (), {"remove_slot": 0}), dev),
        (("p5d_dynamic_1", "dynamic", 14, 6, 108, (), {"remove_slot": 1}), dev),
        (("p5d_scale_0", "deploy", 6, 3, 109, (), None), dev),
        (("p5d_scale_1", "resource", 6, 3, 110, (), None), dev),
        (("p5d_scale_2", "cross", 6, 3, 111, (), None), dev),
        (("p5d_scale_3", "deploy", 6, 3, 112, (), None), dev),
    ]
    for (tid, cat, n, m, seed, blocked, dyn), bucket in plans:
        bucket.append(make_task(tid, cat, n, m, seed, blocked, dyn))
    # 30 sealed: 10 hard, 10 very hard, 10 extreme, balanced families.
    specs = [
        ("deploy", [10, 12, 14, 16, 18, 20, 22, 24]),
        ("resource", [10, 12, 14, 16, 18, 20, 22, 24]),
        ("cross", [10, 12, 14, 16, 18, 20, 22, 24]),
        ("dynamic", [10, 12, 14, 16, 18, 20]),
    ]
    i = 0
    for cat, ns in specs:
        for n in ns:
            i += 1
            if i > 30:
                break
            m = max(3, (n + 2) // 3)
            dyn = {"remove_slot": i % m} if cat == "dynamic" else None
            t = make_task(f"p5s_{cat}_{i:02d}", cat, n, m, 5000 + i, (), dyn)
            sealed.append(t)
    # Fill to exactly 30 with resource/cross variants if needed
    while len(sealed) < 30:
        i += 1
        n = 10 + (i % 5) * 2
        m = max(3, (n + 2) // 3)
        sealed.append(make_task(f"p5s_cross_{i:02d}", "cross", n, m, 6000 + i))
    ordered = sorted(sealed, key=lambda t: (t["n"], t["id"]))
    for i, t in enumerate(ordered):
        t["difficulty"] = "hard" if i < 10 else "very_hard" if i < 20 else "extreme"
    return dev, sealed


def _allowed(task, w):
    return task["allowed"].get(w, task["allowed"].get(str(w), []))


def _deps(task, w):
    return task["deps"].get(w, task["deps"].get(str(w), []))


def spec_for(task, blocked=()):
    blocked = set(blocked)
    name = task["id"]
    types = {"W": task["workloads"], "S": [s for s in task["slots"] if s not in blocked]}
    actions = []
    for w in range(task["n"]):
        for s in _allowed(task, w):
            if s in blocked:
                continue
            pre = [f"!assigned(w{w})", f"!used(s{s})"]
            pre += [f"assigned(w{p})" for p in _deps(task, w)]
            actions.append({
                "name": f"assign_w{w}_s{s}",
                "params": [],
                "pre": pre,
                "effects": [{"target": "assigned", "index": f"w{w}", "value": "true"},
                            {"target": "used", "index": f"s{s}", "value": "true"}],
                "unmodeled": False,
            })
    goal = "forall(?w in W, assigned(?w))"
    spec = {
        "name": name, "version": 1, "description": "phase5 assignment",
        "types": types, "enums": {}, "constants": {},
        "variables": [
            {"name": "assigned", "kind": "state", "type": "bool", "entity": "W",
             "default": False, "init": "false"},
            {"name": "used", "kind": "state", "type": "bool", "entity": "S",
             "default": False, "init": "false"},
        ],
        "actions": actions, "rules": [], "invariants": [], "terminations": [],
        "goal": goal, "reward": "0.0", "horizon": task["n"], "discount": 1.0,
        "max_ground_actions": max(4096, task["n"] * task["m"] + 16),
    }
    return spec


def write_specs(dev, sealed):
    SPECS.mkdir(parents=True, exist_ok=True)
    for t in dev + sealed:
        p = SPECS / f"{t['id']}.json"
        p.write_text(json.dumps(spec_for(t), indent=2))
        t["spec"] = str(p)
    manifest = {"dev": dev, "sealed": sealed,
                "counts": {"dev": len(dev), "sealed": len(sealed)}}
    (RAW / "phase5_manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


# ------------------------------ native state ------------------------------

def parse(label):
    m = re.match(r"^assign_w(\d+)_s(\d+)(?:\(\))?$", label)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.match(r"^assign_w(\d+)\((s\d+)\)$", label)
    if m:
        return int(m.group(1)), int(m.group(2)[1:])
    m = re.match(r"^assign\((w\d+),(s\d+)\)$", label)
    return (int(m.group(1)[1:]), int(m.group(2)[1:])) if m else (None, None)


def initial_state(task):
    return {"assigned": {}, "used": set()}


def apply(state, label, task):
    w, s = parse(label)
    if w is None:
        return False, "bad label"
    if w in state["assigned"]:
        return False, "workload already assigned"
    if s in state["used"]:
        return False, "slot occupied"
    if s not in _allowed(task, w):
        return False, "incompatible slot"
    if any(p not in state["assigned"] for p in _deps(task, w)):
        return False, "dependency not assigned"
    state["assigned"][w] = s
    state["used"].add(s)
    return True, None


def goal(task, state):
    if len(state["assigned"]) != task["n"]:
        return False
    for w, s in state["assigned"].items():
        if s not in _allowed(task, w):
            return False
    return True


def replay(task, plan):
    st = initial_state(task)
    for a in plan:
        ok, err = apply(st, a, task)
        if not ok:
            return False, err, st
    return goal(task, st), None, st


def plan_labels(task, blocked=()):
    """Independent deterministic assignment plan (matching) for verification only."""
    allowed = {w: [s for s in _allowed(task, w) if s not in blocked] for w in range(task["n"])}
    match = {}
    owner = {}
    def dfs(w, seen):
        for s in allowed[w]:
            if s in seen:
                continue
            seen.add(s)
            if s not in owner or dfs(owner[s], seen):
                owner[s] = w
                match[w] = s
                return True
        return False
    # dependencies do not affect assignment existence; order by dependency depth
    for w in range(task["n"]):
        if not dfs(w, set()):
            return []
    order = sorted(range(task["n"]), key=lambda w: (len(_deps(task, w)), w))
    return [f"assign(w{w},{match[w]})" for w in order]
