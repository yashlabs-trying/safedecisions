"""Candidates are (initial memory, transition function, descriptor) triples."""
import ctypes
from functools import lru_cache

from .build import LIBRARY
from .tree import A

I = ctypes.c_int


@lru_cache(maxsize=1)
def _native():
    try:
        lib = ctypes.CDLL(str(LIBRARY))
    except OSError as exc:
        raise RuntimeError("Build the register fitter with python -m phase27.build") from exc
    lib.fit.argtypes = [I, ctypes.POINTER(I), ctypes.POINTER(I), I, ctypes.POINTER(I)]
    lib.fit.restype = I
    return lib


def register(v):
    """Execute the same update and output semantics as counter.cpp."""
    mode, n, k, h, *ops = v

    def step(x, u):
        d = ops[u]
        z = 0 if d == 9 else (n if mode == 2 else n - 1) if d == 10 else x + d
        if mode == 0:
            return (max(0, z) % n, int(z >= n))
        if mode == 1:
            return (z % n, int(z % n < k))
        return (min(n, max(0, z)), int(z <= 0))
    return (h, step, ('reg', *v))


def counters(t):
    if set(t.y.values()) != {0, 1}:
        return []
    v = [x for e in t.edges for x in e]
    cap = 4096
    buf = (I * (8 * cap))()
    diag = (I * 2)()
    count = _native().fit(len(t.edges), (I * len(v))(*v), buf, cap, diag)
    if count < 0:
        raise ValueError('malformed observation tree')
    t.info.update(attempts=diag[0], truncated=diag[1], reg_count=count)
    vals = [buf[i * 8:i * 8 + 8] for i in range(count)]

    def cost(v):
        m, n, k, h, *ds = v
        return (n + sum((abs(x) if x <= 8 else 2 for x in ds)) + len(set(ds)), n, k, v)
    vals.sort(key=cost)
    return [register(v) for v in vals]


def visible(t):
    """Learn per-action integer operations and prefer a shared modulus."""
    obs = [t.y[()]] + [y for p, a, y in t.edges]
    data = [{} for _ in A]
    for p, u, y in t.edges:
        x = obs[p]
        if data[u].setdefault(x, y) != y:
            return []
    hi = max(obs)
    sets = []
    for d in data:
        if len(d) < 2:
            return []
        x, y = next(iter(d.items()))
        delta = y - x
        choices = []

        def add(desc, fn):
            if all((fn(a) == b for a, b in d.items())):
                choices.append((desc, fn))
        add(('const', y), lambda a, y=y: y)
        add(('plus', delta), lambda a, z=delta: a + z)
        add(('xor', x ^ y), lambda a, z=x ^ y: a ^ z)
        for z in sorted({b - a for a, b in d.items()}, key=abs, reverse=True):
            add(('clip', z, hi), lambda a, z=z: max(0, min(hi, a + z)))
        for n in range(hi + 1, 65):
            add(('mod', delta % n, n), lambda a, z=delta, n=n: (a + z) % n)
        for k in range(max(1, hi.bit_length()), 9):
            for j in range(1, k):
                add(('rol', j, k), lambda a, k=k, j=j: (a << j | a >> k - j) & (1 << k) - 1)
        if not choices:
            return []
        sets.append(choices)

    def model(ops):
        return (t.y[()], lambda s, a: ((v := ops[a][1](s)), v), ('vis',) + tuple((x[0] for x in ops)))
    result = []
    for n in range(hi + 1, 65):
        ops = [next((v for v in l if v[0][0] == 'mod' and v[0][-1] == n), l[0]) for l in sets]
        if sum((v[0][0] == 'mod' for v in ops)) >= 2:
            result.append(model(ops))
    result.append(model([c[0] for c in sets]))
    for u, l in enumerate(sets):
        for v in l[:6]:
            result.append(model([v if j == u else c[0] for j, c in enumerate(sets)]))
    return list({m[2]: m for m in result}.values())


def delay(t):
    """Search a delayed action bit with an optional clearing action."""
    if set(t.y.values()) != {0, 1}:
        return []
    result = []
    for k in range(1, 13):
        for reset in [-1, *A]:
            vals = {}
            valid = True
            for p, y in t.y.items():
                if not p:
                    continue
                a = p[-k - 1] if len(p) > k and reset not in p[-k - 1:-1] else -1
                if vals.setdefault(a, y) != y:
                    valid = False
                    break
            if valid and len(vals) >= 4:

                def step(s, u, k=k, r=reset, v=vals):
                    return (() if u == r else (s + (u,))[-k:], v.get(s[0] if len(s) == k else -1, v[-1]))
                result.append(((), step, ('delay', k, reset, tuple(sorted(vals.items())))))
    return result


def efsm(t):
    return visible(t) + delay(t)


def evaluate(m, t):
    """Reconstruct candidate states at every snapshot or reject it."""
    s, f, _ = m
    states = [s]
    for p, u, y in t.edges:
        z = f(states[p], u)
        if z is None or z[1] != y:
            return None
        states.append(z[0])
    return states
