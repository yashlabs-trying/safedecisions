"""Observation tree and an explicitly selected finite-state specialist."""
import collections
import functools
import itertools
import random

A = range(4)


class Empty(Exception):
    pass


class Tree:
    """Prefix cache. Only a newly visited edge consumes an action."""

    def __init__(self, y, query, budget):
        self.y = {(): y}
        self.ask = query
        self.node = {(): 0}
        self.edges = []
        self.info = {}
        self.budget = budget

    def left(self):
        return self.budget - len(self.edges)

    def get(self, p):
        if p not in self.y:
            self.get(p[:-1])
            if not self.left():
                raise Empty
            i = self.node[p[:-1]]
            u = p[-1]
            x = self.ask(i, u)
            self.edges.append((i, u, x))
            self.y[p] = x
            self.node[p] = len(self.edges)
        return self.y[p]

    def experiment(self):
        """Four unary paths and a mixed word cost 83 distinct edges."""
        for u in A:
            self.get((u,) * 17)
        self.get((0, 0, 1, 0, 2, 0, 3, 1, 1, 2, 1, 3, 2, 2, 3, 3, 0))

    def passive(self):
        r = random.Random(732)
        return tuple((r.randrange(4) for _ in range(50)))


def finite(start, trans, name):
    return (start, lambda s, a: trans.get((s, a)), name)


def sharp(t, adaptive):
    """Bounded L# variant using apartness witnesses and sampled conformance probes."""
    basis = [()]
    latest = None
    rng = random.Random(732)
    i = 0

    def refresh():
        nonlocal witness

        @functools.lru_cache(None)
        def witness(p, q):
            if p == q:
                return None
            pairs = []
            for u in A:
                a = p + (u,)
                b = q + (u,)
                if a in t.y and b in t.y:
                    if t.y[a] != t.y[b]:
                        return (u,)
                    pairs.append((u, a, b))
            return min(((u,) + w for u, a, b in pairs if (w := witness(a, b))), key=len, default=None)
    witness = None
    try:
        for _ in range(300):
            for s in basis:
                for a in A:
                    t.get(s + (a,))
            refresh()
            fr = list(dict.fromkeys((s + (a,) for s in basis for a in A if s + (a,) not in basis)))
            opts = {p: [s for s in basis if not witness(p, s)] for p in fr}
            new = next((p for p in fr if not opts[p]), None)
            if new is not None:
                basis.append(new)
                continue
            clash = next((p for p in fr if len(opts[p]) > 1), None)
            if clash is not None:
                vs = opts[clash]
                words = [witness(x, y) for x, y in itertools.combinations(vs, 2)]
                w = min(words, key=len)
                if adaptive:

                    def score(a):
                        return max(collections.Counter((t.y[x + (a,)] for x in vs)).values())
                    u = min(A, key=score)
                    if score(u) < len(vs):
                        w = (u,)
                t.get(clash + w)
                continue
            dest = {p: v[0] for p, v in opts.items()}
            trans = {(s, a): (dest.get(s + (a,), s + (a,)), t.y[s + (a,)]) for s in basis for a in A}
            states = {(): ()}
            bad = None
            for p, y in t.y.items():
                if not p:
                    continue
                s = states[p[:-1]]
                q, b = trans[s, p[-1]]
                states[p] = q
                if b != y:
                    bad = p
                    break
            # Transfer a counterexample suffix back to the representative state.
            if bad:
                latest = None
                before = t.left()
                for j in range(1, len(bad)):
                    pref = bad[:j]
                    q = states[pref]
                    tail = bad[j:]
                    if t.get(q + tail) != t.y[bad]:
                        break
                if before == t.left():
                    break
                continue
            latest = finite((), trans, 'Lsharp')
            if not t.left():
                break
            i += 1
            p = (i - 1,) * 9 if i <= 4 else tuple((rng.randrange(4) for _ in range(10)))
            t.get(p)
    except Empty:
        pass
    t.info['states'] = len(basis)
    return latest
