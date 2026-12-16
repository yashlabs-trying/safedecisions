"""Offline, independent descriptor interpreter. Never imported by discovery."""
from collections import deque

from .worlds import tick


def decode(d, init):
    t, *v = d
    if t == 'reg':
        mode, n, k, s, *ops = v

        def f(x, u):
            op = ops[u]
            z = 0 if op == 9 else n - (mode != 2) if op == 10 else x + op
            if mode == 0:
                return (max(z, 0) % n, int(z >= n))
            if mode == 1:
                return (z % n, int(z % n < k))
            return (max(0, min(n, z)), int(z <= 0))
    elif t == 'vis':
        s = init

        def f(x, u):
            op, a, *tail = v[u]
            if op == 'const':
                z = a
            elif op == 'xor':
                z = x ^ a
            elif op == 'plus':
                z = x + a
            elif op == 'mod':
                z = (x + a) % tail[0]
            elif op == 'clip':
                z = min(tail[0], max(0, x + a))
            elif op == 'rol':
                z = (x << a | x >> tail[0] - a) % 2 ** tail[0]
            else:
                raise ValueError(op)
            return (z, z)
    elif t == 'delay':
        k, r, db = v
        db = dict(db)
        s = ()

        def f(x, u):
            y = db.get(x[0], db[-1]) if len(x) == k else db[-1]
            return (() if u == r else (x + (u,))[-k:], y)
    elif t == 'expr':
        _, shape, n, h, k0, k1, *ops = v
        s = (h, init)

        def f(st, u):
            x, prev = st
            z = x * ops[2 * u] + ops[2 * u + 1]
            if shape == 0:
                z = z % n
            elif shape == 2:
                z = n - 1 - abs(z % (2 * n - 2) - n + 1)
            else:
                z = min(n - 1, max(0, z))
            y = int(z < [k0, k1][prev])
            return ((z, y), y)
    elif t == 'logic':
        n, k, reset, a, b, c, vals = v
        s = (0, 0)

        def f(st, u):
            x, h = st
            if u == a:
                return ((x ^ 1, (h + 1) % n), 0)
            if u == b:
                return ((1, h), 0)
            if u == c:
                return ((0, h * (1 - reset)), 0)
            return (st, vals[2 * x + (h == k)])
    elif t == 'list':
        ops, end, k, vals = v
        s = ()

        def f(x, u):
            a = ops[u]
            if a == 3:
                return ((), vals[0])
            if a == 2:
                if not x:
                    return ((), vals[1])
                return (x[1:] if end == 0 else x[:-1], vals[3 + x[end]])
            if len(x) == k:
                return (x, vals[2])
            return (x + (a,), vals[0])
    elif t == 'switch':
        n, k, p, q, mode, clear, h, *ops = v
        s = (h, 0)

        def f(st, u):
            x, b = st
            a = ops[u]
            if not a:
                return (st, int(x < k))
            if a == 1:
                return (((x + [p, q][b]) % n, b), 0)
            if a == 2:
                return ((x, 1 if mode else b ^ 1), 0)
            return ((0, b * (1 - clear)), 0)
    elif t == 'period':
        n, k, mask, ops = v
        s = (init, 0)

        def f(st, u):
            x, h = st
            h = (h + int(bool(mask & 1 << u))) % n
            m, b = ops[u][h == k]
            y = m * x + b
            return ((y, h), y)
    else:
        raise ValueError(t)
    return (s, f)


def check_pool(world, candidates, edges, tapes, predictions):
    """Check candidate availability after the real-query budget is closed."""
    truth = {}
    initial = tuple(world["init"])
    for rank, desc in enumerate(candidates, 1):
        memory, step = decode(desc, initial[0])
        states = [memory]
        for p, a, y in edges:
            nxt, predicted = step(states[p], a)
            if predicted != y:
                raise ValueError("inconsistent survivor")
            states.append(nxt)
        if rank == 1:
            for tape, forecast in zip(tapes, predictions):
                state = memory
                values = []
                for a in tape:
                    state, output = step(state, a)
                    if not 0 <= output < 2**53:
                        break
                    values.append(output)
                if values != forecast:
                    raise ValueError("descriptor forecast mismatch")
        start = (initial, memory)
        pending = deque([start])
        seen = {start}
        mismatch = False
        while pending and not mismatch:
            real, mem = pending.popleft()
            for a in range(4):
                if (real, a) not in truth:
                    truth[real, a] = tick(world, real, a)
                new = truth[real, a]
                nxt, output = step(mem, a)
                if new[0] != output or not 0 <= output < 2**53:
                    mismatch = True
                    break
                pair = (new, nxt)
                if pair not in seen:
                    seen.add(pair)
                    pending.append(pair)
                    if len(seen) > 50000:
                        raise RuntimeError("equivalence audit exceeded state cap")
        if not mismatch:
            return rank
    return 0
