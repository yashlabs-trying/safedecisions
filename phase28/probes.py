"""Budgeted experiments on a shared Phase 27 observation tree."""
from itertools import permutations
from collections import Counter

from phase27.tree import A


def collision(t):
    """Find equal observations where applying the same action yields distinct results."""
    seen = {}
    for p, y in t.y.items():
        if not p:
            continue
        key = (t.y[p[:-1]], p[-1])
        if key in seen and seen[key][0] != y:
            return [seen[key][1], p[:-1], p[-1]]
        seen[key] = (y, p[:-1])
    return None


def signal(t):
    high = {u for p, u, y in t.edges if y == 1}
    if set(t.y.values()) == {0, 1} and len(high) == 1:
        return next(iter(high))
    return None


def challenge(t, pool, rng):
    """Choose a distinguishing suffix by vote disagreement per new edge."""
    sample = pool if len(pool) <= 14 else [pool[0]] + rng.sample(pool[1:], 13)
    prefixes = list(t.y)
    starts = [()] + rng.sample(prefixes, min(7, len(prefixes)))
    if t.info.get('collision'):
        starts += t.info['collision'][:2]
    candidates = []
    sensor = signal(t)
    for p in starts:
        for a in A:
            candidates.append((p, (a,)))
            if sensor is not None and a != sensor:
                candidates.append((p, (a, sensor)))
                candidates.append((p, (a,) * rng.choice([2, 3, 5, 8]) + (sensor,)))
            else:
                candidates.append((p, (a,) * rng.choice((2, 4, 6))))
        for _ in range(2):
            w = tuple(rng.choices(A, k=rng.randint(2, 6)))
            candidates.append((p, w + ((sensor,) if sensor is not None else ())))
    best = -1
    target = None
    for p, word in candidates:
        states = [s[t.node[p]] for _, s in sample]
        cost = 0
        for a in word:
            p = p + (a,)
            if p not in t.y:
                cost += 1
            if cost > t.left():
                break
            out = [m[1](s, a) for (m, _), s in zip(sample, states)]
            if cost:
                votes = Counter((y for s, y in out))
                if len(votes) > 1:
                    gain = (len(out) ** 2 - sum((n * n for n in votes.values()))) / cost
                    if gain > best:
                        best = gain
                        target = p
                    if best >= len(out) ** 2 / 2:
                        return target
                    break
            states = [s for s, _ in out]
    return target


def first(t):
    """Test short paths and sequence order before committing to 17-step unary probes."""
    for a in A:
        t.get((a,) * 4)
    t.get((0, 0, 1, 0, 2, 0, 3, 1, 1, 2, 1, 3, 2, 2, 3, 3, 0))
    if set(t.y.values()) == {0}:
        for u, v in permutations(A, 2):
            t.get((u, v))
    if 3 <= len(set(t.y.values())) <= 5 and len({t.y[a,] for a in A}) == 2:
        first = Counter((t.y[a,] for a in A))
        rr = [a for a in A if first[t.y[a,]] == 1]
        if rr:
            for a, b in permutations([u for u in A if u != rr[0]], 2):
                t.get((a, b, rr[0]))
    r = signal(t)
    if r is not None and all((t.y[(u,) * i] == t.y[u,] for u in A for i in range(1, 5))):
        for a in A:
            if a != r:
                for n in (1, 2, 4, 8):
                    t.get((a,) * n + (r,))
        if signal(t) == r or len(t.edges) > 59:
            t.info['early'] = True
            return
    need = sum(((a,) * i not in t.y for a in A for i in range(1, 18)))
    if t.left() >= need:
        t.experiment()
    else:
        t.info['early'] = True
