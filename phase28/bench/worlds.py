"""Frozen Phase 28 generators. No global modifications to Phase 27."""
import json
from pathlib import Path

from phase27.bench import worlds as W
from phase27.bench.run import HERE as PHASE27

HERE = Path(__file__).resolve().parent


def historical():
    return W.read(PHASE27 / "fixed.json") + json.loads((HERE / "audit100.json").read_text())


def trace(w, seq):
    state = tuple(w["init"])
    outputs = []
    for a in seq:
        state = tick(w, state, a)
        outputs.append(state[0])
    return outputs


def suites():
    old = historical()
    first = gen((HERE / "seed.txt").read_text().strip())
    second = make((HERE / "second-seed.txt").read_text().strip(), first)
    return {"fixed": old[:500], "audit100": old[500:], "fresh": first, "repeat": second}


def collision(w, limit=600):
    t = W.tapes(w)
    rng = W.rand(w['tape'] + 'witness')
    seen = {}
    for stream in t + [[rng.randrange(4) for _ in range(limit)]]:
        z = tuple(w['init'])
        hist = []
        for u in stream[:limit]:
            z1 = tick(w, z, u)
            key = (z[0], u)
            if key in seen and seen[key][0] != z1[0]:
                return [seen[key][1], hist, u]
            seen.setdefault(key, (z1[0], hist))
            z = z1
            hist = hist + [u]
    return None


def tick(w, z, u):
    if w['level'] < 9:
        return W.tick(w, z, u)
    x, h, j = z
    a = w['permutation'][u]
    n, k, b, c, init = w['params']
    f = w['family']
    if f == 'affine_mix':
        h = (b * h + c, h - 2, 0, h + 3)[a] % n
        return (int(h < k), h, 0)
    if f == 'stack':
        v = 0
        if a < 2:
            if j == k:
                v = 2
            else:
                h = 2 * h + a
                j += 1
        elif a == 2:
            if j == 0:
                v = 1
            else:
                v = 3 + h % 2
                j -= 1
                h //= 2
        else:
            h = j = 0
        return (w['emissions'][v], h, j)
    if f == 'periodic_reset':
        if a == 0:
            h = (h + 1) % k
            x = b if h == 0 else x + c
        elif a == 1:
            x = init
        elif a == 2:
            x = 0
        return (x, h, 0)
    if f == 'conditional_read':
        if a == 0:
            h = (h + 1) % n
        if a == 1:
            h = (h + b) % n
        if a == 2:
            h = 0
        return (int(a == 3 and h < k), h, 0)
    if f == 'delay_window':
        h = [h + 1, h + b, h - 2, 0][a] % n
        return (j, h, int(h < k))
    if f == 'two_rates':
        if a == 0:
            h = (h + 1) % n
        if a == 1:
            j = (j + 1) % k
        if a == 2:
            h = j = 0
        return (int((h + j) % b == 0), h, j)
    if f == 'cooldown_latch':
        if j:
            j -= 1
        elif a == 0:
            h = 1 - h
            j = k
        elif a == 1:
            h = 0
        elif a == 2:
            h = 1
        return (int(a == 3 and h), h, j)
    if f == 'alternate_bounds':
        if a == 3:
            j = 1 - j
        h = [h + 1, h + b, 0, h][a] % (n if j == 0 else n + c)
        return (int(h < k), h, j)
    raise ValueError(f)


def signature(w):
    return W.sha(W.enc([w['init'][0], trace(w, W.FIXED)]))


def gen(seed):
    seen = set((HERE / 'exclude.txt').read_text().splitlines())
    seen.update((signature(w) for w in historical()))
    raw = W.generate(seed)
    out = []
    spare = None
    for w in raw:
        if signature(w) in seen:
            if spare is None:
                spare = W.generate(seed + 'spare')
            w = next((v for v in spare if v['family'] == w['family'] and signature(v) not in seen))
        seen.add(signature(w))
        out.append(w)
    for i, f in enumerate(['affine_mix', 'stack', 'periodic_reset', 'conditional_read', 'delay_window', 'two_rates', 'cooldown_latch', 'alternate_bounds']):
        for j in range(25):
            for rep in range(1000):
                key = W.sha(W.enc([seed, f, j, rep]))
                r = W.rand(key)
                n = r.randint(11, 36)
                k = r.randint(2, 7)
                b = r.randint(2, 3)
                c = r.randint(1, 4)
                init = r.randint(1, 8)
                z = [0, 0, 0]
                if f in ('affine_mix', 'conditional_read', 'alternate_bounds', 'delay_window'):
                    z[1] = r.randrange(n)
                    if f in ('affine_mix', 'alternate_bounds'):
                        z[0] = int(z[1] < k)
                if f == 'periodic_reset':
                    z[0] = init
                w = dict(level=9 + i // 4, family=f, params=[n, k, b, c, init], init=z, tape=key, permutation=r.sample(range(4), 4))
                if f == 'stack':
                    w['emissions'] = r.sample(range(5), 5)
                if signature(w) in seen or not collision(w):
                    continue
                seen.add(signature(w))
                w['id'] = W.sha(W.enc(w))[:20]
                out.append(w)
                break
            else:
                raise AssertionError(f)
    W.rand(seed + 'shuffle').shuffle(out)
    return out


def make(seed, first):
    avoid = {signature(w) for w in first}
    items = gen(seed)
    spare = None
    for i, w in enumerate(items):
        if signature(w) in avoid:
            if spare is None:
                spare = gen(seed + 'extra')
            w = items[i] = next((t for t in spare if t['family'] == w['family'] and signature(t) not in avoid))
        avoid.add(signature(w))
    return items
