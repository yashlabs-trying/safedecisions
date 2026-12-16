"""Phase 28 candidate generation and bounded counterexample refinement."""
import ctypes as C
from functools import lru_cache
import random

from phase27.committee import search as phase27_search
from phase27.rules import counters, efsm, evaluate
from phase27.tree import Tree

from .build import LIBRARY
from .probes import challenge, collision, first, signal
from .programs import bool_rules, complexity, list_rules, periodic, program, switch

I = C.c_int
P = C.POINTER(I)


@lru_cache(maxsize=1)
def _native():
    try:
        lib = C.CDLL(str(LIBRARY))
    except OSError as error:
        raise RuntimeError("Run python -m phase28.build before discovery") from error
    lib.synth.argtypes = [I, P, I, I, P, C.POINTER(C.c_longlong)]
    lib.guards.argtypes = [I, P, P, I]
    lib.synth.restype = lib.guards.restype = I
    return lib


def _edges(tree):
    return (I * (3 * len(tree.edges)))(*(v for row in tree.edges for v in row))


def _switches(tree):
    cap, width = 650000, 11
    buf = (I * (cap * width))()
    count = _native().guards(len(tree.edges), _edges(tree), buf, cap)
    if not 0 <= count <= cap:
        raise ValueError("invalid input to guarded synthesis")
    tree.info["switch_consistent"] = count
    indices = range(count)
    if count > 800:
        tree.info["sampled_switch"] = True
        tree.info["incomplete"] = True
        indices = sorted(random.Random(876).sample(indices, 800))
    return [switch(buf[j * width:(j+1) * width]) for j in indices]


def _expressions(tree):
    cap, width = 112, 14
    buf = (I * (4 * width * cap))()
    stats = (C.c_longlong * 3)()
    num = _native().synth(len(tree.edges), _edges(tree), tree.y[()], cap, buf, stats)
    if not 0 <= num <= 4 * cap:
        raise ValueError("invalid input to expression synthesis")
    tried, matched, cuts = stats
    tree.info.update(tried=tried, matched=matched, bounds_cut=cuts, retained=num)
    if cuts or matched > num:
        tree.info["incomplete"] = True
    return [program(buf[j * width:(j+1) * width], tree.y[()]) for j in range(num)]


def proposals(tree):
    """Gate expensive searches by the output alphabet and history collisions."""
    values = set(tree.y.values())
    tree.info["collision"] = collision(tree)
    if len(values) > 5 and tree.info["collision"]:
        return list(periodic(tree))
    if 3 <= len(values) <= 5:
        return list(list_rules(tree))
    if values != {0, 1}:
        return []
    sensor = signal(tree)
    models = []
    if sensor is not None:
        models.extend(_switches(tree))
        if tree.y[(sensor,)] == 0:
            models.extend(bool_rules(tree, sensor))
    if any(path and len(set(path)) == 1 and y != tree.y[(path[0],)]
           for path, y in tree.y.items()):
        models.extend(_expressions(tree))
    return models


def _checked(models, tree):
    """Replay all evidence before admitting a candidate, keeping its per-node memory."""
    pool = []
    for model in models:
        states = evaluate(model, tree)
        if states is not None:
            pool.append((model, states))
    return pool


def replay(tree: Tree):
    """Spend the action budget once, then expand Phase 27's pool on that evidence."""
    old = phase27_search(tree, "mixed", True)
    tree.info["phase27_survivors"] = len(old)
    extra = _checked(proposals(tree), tree)
    return tuple(sorted(list(old) + [m for m, _ in extra], key=complexity))


def active(tree: Tree):
    """Adapt both the initial experiments and later disagreement probes."""
    first(tree)

    def build():
        models = efsm(tree)
        if not tree.info.get("early"):
            models.extend(counters(tree))
            if tree.info.get("truncated"):
                tree.info["incomplete"] = True
        models.extend(proposals(tree))
        return _checked(sorted(models, key=complexity), tree)

    pool = build()
    tree.info["initial"] = len(pool)
    rng = random.Random(144)
    passive = tree.passive()
    fallback = iter(passive[:i] for i in range(1, len(passive)+1))
    while tree.left():
        target = challenge(tree, pool, rng) if len(pool) > 1 else None
        if target is None:
            target = next(fallback)
        else:
            tree.info["challenges"] = tree.info.get("challenges", 0) + 1
        offset = len(tree.edges)
        tree.get(target)
        before = len(pool)
        for parent, u, y in tree.edges[offset:]:
            live = []
            for model, states in pool:
                state, predicted = model[1](states[parent], u)
                if y == predicted:
                    states.append(state)
                    live.append((model, states))
            pool = live
        if before != len(pool):
            tree.info.setdefault("cuts", []).append((len(tree.edges), before, len(pool)))
        # Revisit large sampled switch families when few explanations remain.
        if len(pool) < 8 and tree.info.get("switch_consistent", 0) > 800 and before > len(pool):
            pool = build()
            tree.info["rebuilds"] = tree.info.get("rebuilds", 0) + 1
        if not pool:
            while tree.left():
                tree.get(next(fallback))
            pool = build()
            tree.info["refit"] = True
    return tuple(model for model, _ in pool)
