"""Pool selection and disagreement-driven experiments."""
import collections
import random

from .tree import A
from .rules import counters, efsm, evaluate


def discriminate(pool, t):
    """Maximize vote disagreement per unpaid edge from sampled snapshots."""
    rng = random.Random(808 + len(t.edges))
    vs = pool if len(pool) <= 28 else [pool[0]] + rng.sample(pool[1:], 27)
    prefixes = list(t.y)
    best = (-1, None)
    for p in [()] + rng.sample(prefixes, min(9, len(prefixes))):
        nodes = [(p, [s[t.node[p]] for m, s in vs])]
        for depth in range(1, 4):
            nxt = []
            for q, states in nodes:
                for u in A:
                    word = q + (u,)
                    z = [m[1](s, u) for (m, _), s in zip(vs, states)]
                    counts = collections.Counter((x[1] for x in z))
                    if len(counts) > 1:
                        cost = sum((word[:j] not in t.y for j in range(len(p) + 1, len(word) + 1)))
                        if cost and cost <= t.left():
                            gain = (len(vs) ** 2 - sum((v * v for v in counts.values()))) / cost
                            if gain > best[0]:
                                best = (gain, word)
                    elif depth < 3:
                        nxt.append((word, [x[0] for x in z]))
            nodes = nxt
            if best[0] >= len(vs) ** 2 / 2:
                return best[1]
    return best[1]


def _fit(tree, family):
    models = []
    if family in ("mixed", "efsm"):
        models.extend(efsm(tree))
    if family in ("mixed", "register"):
        models.extend(counters(tree))
    return [(model, states) for model in models
            if (states := evaluate(model, tree)) is not None]


def search(tree, family, active):
    tree.experiment()
    passive = tree.passive()
    fallback = iter(passive[:i] for i in range(1, len(passive) + 1))
    if not active:
        while tree.left():
            tree.get(next(fallback))

    pool = _fit(tree, family)
    tree.info["initial"] = len(pool)
    while tree.left():
        word = discriminate(pool, tree) if len(pool) > 1 else None
        if word is None:
            word = next(fallback)
        else:
            tree.info["active"] = tree.info.get("active", 0) + 1
        offset = len(tree.edges)
        tree.get(word)
        for parent, action, observed in tree.edges[offset:]:
            live = []
            for model, states in pool:
                state, predicted = model[1](states[parent], action)
                if predicted == observed:
                    states.append(state)
                    live.append((model, states))
            pool = live
        if not pool:
            # The final observations may expose a rule missing from the first search.
            while tree.left():
                tree.get(next(fallback))
            tree.info["refit"] = True
            pool = _fit(tree, family)
    return tuple(model for model, _ in pool)


def unanimous(models):
    """Preserve independent latent memories, stopping at the first disagreement."""
    def step(states, action):
        if len(states) != len(models):
            raise ValueError("wrong committee width")
        outputs = [model[1](state, action) for model, state in zip(models, states)]
        if any(y != outputs[0][1] for _, y in outputs):
            return None
        return tuple(state for state, _ in outputs), outputs[0][1]

    return tuple(m[0] for m in models), step, "unanimous"
