"""Executable candidate grammars. State is immutable across snapshot branches."""
from itertools import permutations, product
from math import log2

from phase27.tree import A


def program(row, init):
    """One affine map per action, a boundary operator and a binary output guard."""
    cost, shape, n, h, k0, k1, *ops = row

    def step(state, u):
        x, prev = state
        z = ops[u * 2] * x + ops[u * 2 + 1]
        if shape == 0:
            z %= n
        elif shape == 2:
            z %= 2 * n - 2
            z = min(z, 2 * n - 2 - z)
        else:
            z = max(0, min(n - 1, z))
        y = int(z < (k1 if prev else k0))
        return ((z, y), y)
    return ((h, init), step, ('expr', *row))


def switch(row):
    """A separate mode bit changes the speed of a hidden clock."""
    n, k, p, q, mode, clear, h, *ops = row

    def step(state, u):
        x, b = state
        op = ops[u]
        if op == 0:
            return (state, int(x < k))
        if op == 1:
            x = (x + (q if b else p)) % n
        elif op == 2:
            b = 1 if mode else 1 - b
        else:
            x, b = (0, 0 if clear else b)
        return ((x, b), 0)
    return ((h, 0), step, ('switch', *row))


def list_rules(t):
    """Infer push, pop and clear roles plus the output table for list events."""
    for ops in permutations(range(4)):
        if ops.index(0) > ops.index(1):
            continue
        for end, capacity in product([0, -1], range(1, 13)):

            def move(state, a, ops=ops, end=end, capacity=capacity):
                op = ops[a]
                if op == 3:
                    return ((), 0)
                if op == 2:
                    if not state:
                        return ((), 1)
                    return (state[1:] if end == 0 else state[:-1], 3 + state[end])
                if len(state) >= capacity:
                    return (state, 2)
                return (state + (op,), 0)
            states = [()]
            table = {}
            for p, a, y in t.edges:
                s, kind = move(states[p], a)
                if table.setdefault(kind, y) != y:
                    break
                states.append(s)
            else:
                if len(table) == 5:

                    def step(s, a, fn=move, lut=table):
                        s, k = fn(s, a)
                        return (s, lut[k])
                    yield ((), step, ('list', ops, end, capacity, tuple((table[i] for i in range(5)))))


def bool_rules(t, r):
    """Learn a truth table over the bit and a cyclic equality test."""
    for a, b, c in permutations([u for u in A if u != r]):
        for n in range(2, 11):
            for reset in (0, 1):
                states = [(0, 0)]
                for p, u, y in t.edges:
                    x, h = states[p]
                    if u == a:
                        x, h = (1 - x, (h + 1) % n)
                    if u == b:
                        x = 1
                    if u == c:
                        x, h = (0, 0 if reset else h)
                    states.append((x, h))
                for k in range(n):
                    table = {}
                    for i, (_, u, y) in enumerate(t.edges, 1):
                        if u == r:
                            x, h = states[i]
                            key = 2 * x + int(h == k)
                            if table.setdefault(key, y) != y:
                                break
                    else:
                        for rest in product([0, 1], repeat=4 - len(table)):
                            missing = iter(rest)
                            vals = tuple((table[j] if j in table else next(missing) for j in range(4)))

                            def step(s, u, a=a, b=b, c=c, n=n, k=k, reset=reset, v=vals):
                                x, h = s
                                if u == a:
                                    return ((1 - x, (h + 1) % n), 0)
                                if u == b:
                                    return ((1, h), 0)
                                if u == c:
                                    return ((0, 0 if reset else h), 0)
                                return (s, v[2 * x + int(h == k)])
                            yield ((0, 0), step, ('logic', n, k, reset, a, b, c, vals))


def periodic(t):
    """Fit distinct affine updates conditioned on the phase of an action clock."""
    obs = [t.y[()]] + [v for _, _, v in t.edges]

    def fit(pairs):
        if not pairs:
            return None
        for m in (0, 1, 2, 3, -1, -2):
            offset = pairs[0][1] - m * pairs[0][0]
            if abs(offset) <= 32 and all((y == m * x + offset for x, y in pairs)):
                return (m, offset)
        return None
    data = [[(obs[p], y) for p, a, y in t.edges if a == u] for u in A]
    simple = [fit(z) for z in data]
    if None not in simple:
        return
    for mask in [1, 2, 4, 8, 15]:
        counts = [0]
        for p, a, y in t.edges:
            counts.append(counts[p] + (mask >> a & 1))
        for period in range(2, 10):
            for phase in range(period):
                ops = []
                for u in A:
                    if simple[u] is not None:
                        ops.append((simple[u], simple[u]))
                        continue
                    groups = [[], []]
                    for i, (p, a, y) in enumerate(t.edges, 1):
                        if a == u:
                            groups[counts[i] % period == phase].append((obs[p], y))
                    if any((len({x for x, y in z}) < 2 for z in groups)):
                        break
                    fs = tuple(map(fit, groups))
                    if None in fs:
                        break
                    ops.append(fs)
                if len(ops) == 4:

                    def step(s, a, mask=mask, n=period, k=phase, fs=tuple(ops)):
                        x, h = s
                        h = (h + (mask >> a & 1)) % n
                        m, b = fs[a][h == k]
                        v = m * x + b
                        return ((v, h), v)
                    yield ((obs[0], 0), step, ('period', period, phase, mask, tuple(ops)))


def complexity(m):
    """A stable simplicity heuristic. It does not establish correctness."""
    desc = m[2]
    typ = desc[0]
    if typ == 'expr':
        return desc[1] + 1
    if typ == 'switch':
        n, k, p, q, mode, clear = desc[1:7]
        return 12 + int(log2(n)) + int(log2(k)) + int(log2(p)) + int(log2(q)) + mode + (not clear)
    if typ == 'logic':
        return 10 + int(log2(desc[1])) + sum(desc[-1])
    if typ == 'period':
        return 16 + desc[1]
    if typ == 'list':
        return 12 + int(log2(desc[3]))
    if typ == 'reg':
        _, shape, n, k, h, *ops = desc
        return 4 + int(log2(n)) + int(log2(h + 1)) + int(log2(k)) + sum((0 if d == 0 else 1 if d >= 9 else 1 + int(log2(abs(d))) for d in ops))
    return 0
