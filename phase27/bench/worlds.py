"""Evaluator-only world definitions and exact output oracle for SD500 v1."""
import hashlib, json, random
from pathlib import Path

LEVELS = [['modular', 'saturate', 'bits', 'machine'], ['threshold', 'clock', 'stock', 'latch'], ['coupled', 'pipeline', 'fifo', 'backoff'], ['gated', 'resource', 'modes', 'permissions'], ['late_gate', 'late_pair']]


def enc(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'))


def sha(x):
    return hashlib.sha256(x.encode()).hexdigest()


def rand(key):
    return random.Random(int(sha(str(key)), 16))


def tick(w, z, u):
    if w['level'] >= 6:
        return extra_tick(w, z, u)
    a = w['permutation'][u]
    f = w['family']
    n, b, k = w['params']
    x, h, j = z
    if f == 'modular':
        x = (x + [b, 1, -k, n - x][a]) % n
    elif f == 'saturate':
        x = max(0, min(n, x + [1, b, -k, -x][a]))
    elif f == 'bits':
        x = [x ^ b, (x << 1 | x >> 4) & 31, x ^ k, x + n & 31][a]
    elif f == 'machine':
        x = w['table'][x][a]
    elif f == 'threshold':
        h = [h + 1, h + b, max(0, h - k), 0][a]
        x = int(h >= n)
        if x:
            h -= n
    elif f == 'clock':
        h = [h + 1, h + b, h + 1, 0][a] % n
        x = int(h < k)
    elif f == 'stock':
        if a == 0:
            h = max(0, h - 1)
        if a == 1:
            h = max(0, h - k)
        if a == 2:
            h = min(n, h + b)
        if a == 3:
            h = n
        x = int(h == 0)
    elif f == 'latch':
        h = [h ^ 1, 1, 0, h][a]
        j = [(j + 1) % k, j, 0, j][a]
        x = int(a == 3 and (h or j == k - 1))
    elif f == 'coupled':
        h = (h + [1, b, 0, 0][a]) % n
        j = (j + [1, h, 1, -1][a]) % (k + 2)
        x = int(h <= j)
    elif f == 'pipeline':
        x = h >> k - 1 & 1
        h = (h << 1 | int(a in (0, 2))) & (1 << k) - 1
        if a == 3:
            h = 0
    elif f == 'fifo':
        x = 0
        if a in (0, 1):
            if j < k:
                h = h * 2 + a
                j += 1
            else:
                x = 3
        elif a == 2:
            if j:
                j -= 1
                x = 1 + (h >> j)
                h %= 1 << j
            else:
                x = 4
        else:
            h = j = 0
    elif f == 'backoff':
        if j:
            j -= 1
            x = 0
        elif a == 0:
            h = min(k, h + 1)
            j = min(n, b ** h)
            x = 1
        elif a == 1:
            h = 0
            x = 2
        else:
            x = 3
    elif f == 'gated':
        if a == 1:
            j = 1 - j
        if a == 3:
            h = j = 0
        h = (h + (b if j else 1) * (a == 0)) % n
        x = int(a == 2 and h < k)
    elif f == 'resource':
        if j:
            j -= 1
        elif a == 0:
            h = max(0, h - b)
        elif a == 1:
            h = min(n, h + 1)
        elif a == 2:
            h = max(0, h - 1)
        else:
            h = n
        x = int(h == 0 and (not j))
        if x:
            h = n
            j = k
    elif f == 'modes':
        h = w['table'][h][a]
        j = (j + 1) % (k + 1) if a != 3 else 0
        x = int(h < b and j != k)
    elif f == 'permissions':
        if a == 0:
            h ^= 1 << j
        elif a == 1:
            j = (j + 1) % k
        elif a == 2:
            h |= 1 << (j + 1) % k
        x = int(a == 3 and h >> j & 1)
    elif f in ('late_gate', 'late_pair'):
        h = h + 1 if a == 0 or (f == 'late_pair' and a == 1) else 0
        x = (x + [1, b, -k, 0][a]) % n
        if h == w['limit']:
            x = (x + 1) % n
    else:
        raise ValueError(f)
    return (x, h, j)


def trace(w, seq):
    z = tuple(w['init'])
    out = []
    for a in seq:
        z = tick(w, z, a)
        out.append(z[0])
    return out


def tapes(w):
    r = rand(w['tape'])
    normal = [r.randrange(4) for _ in range(1000)]
    p = w['permutation']

    def remap(seq):
        return [p.index(x) for x in seq]
    stress = remap([0] * 240 + [1] * 24 + [2] * 24 + [3] * 24 + [0, 1, 0, 2, 3, 0, 3, 1] * 16)
    while len(stress) < 1000:
        stress += remap([r.randrange(4)] * r.randrange(1, 28))
    return [normal, stress[:1000]]


def collision(w, limit=600):
    t = tapes(w)
    rng = rand(w['tape'] + 'witness')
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
FIXED = rand('fingerprint').choices(list(range(4)), k=340) + sum(([i] * 235 for i in range(4)), [])


def read(path):
    s = Path(path).read_text()
    rows = json.loads(s)
    if len(rows) != 500 or len({w['id'] for w in rows}) != 500:
        raise ValueError('invalid manifest')
    return rows


def extra_tick(w, z, u):
    f = w['family']
    x, h, j = z
    a = w['permutation'][u]
    n, k, steps = w['params']
    d = steps[a]
    if f == 'random_pulse':
        v = max(0, h + d) if d is not None else 0
        return (int(v >= n), v % n, 0)
    if f == 'random_window':
        h = (h + d) % n if d is not None else 0
        return (int(h < k), h, 0)
    if f == 'random_floor':
        h = max(0, min(n, h + d)) if d is not None else n
        return (int(h == 0), h, 0)
    if f == 'random_ceiling':
        h = max(0, min(n, h + d)) if d is not None else 0
        return (int(h == n), h, 0)
    if f == 'reflect':
        h = h + d if d is not None else 0
        if h < 0:
            h = -h
        if h > n:
            h = 2 * n - h
        return (int(h >= n - k), h, 0)
    if f == 'timer':
        h = [n, max(0, h - 1), max(0, h - k), h][a]
        return (int(h == 0), h, 0)
    if f == 'double':
        h = [2 * h + 1, h + 1, h - 1, 0][a] % n
        return (int(h < k), h, 0)
    if f == 'hysteresis':
        h = max(0, min(n, h + d)) if d is not None else 0
        return (int(h >= n - k or (x and h > k)), h, 0)
    if f == 'small_fsm':
        return tuple(w['mealy'][h][a]) + (0,)
    raise ValueError(f)


def generate(seed):
    out = []
    # Exclude behavior signatures from both earlier 220-world experiments.
    signatures = set(Path(__file__).with_name('excluded.txt').read_text().splitlines())
    for group, fs in [(6, ['random_pulse', 'random_window', 'random_floor', 'random_ceiling']), (7, ['reflect', 'timer', 'double', 'hysteresis']), (8, ['small_fsm'])]:
        for f in fs:
            for i in range(25 if group != 8 else 20):
                for attempt in range(500):
                    key = sha(enc([seed, f, i, attempt]))
                    r = rand(key)
                    n = r.randint(9, 39)
                    k = r.randint(1, min(8, (n - 1) // 2))
                    p = r.sample(range(4), 4)
                    steps = [r.randint(1, 8), -r.randint(1, 8), r.randint(-8, 8), None]
                    h = r.randrange(n)
                    x = int(h < k) if f in ['random_window', 'double'] else int(h == 0) if f in ['random_floor', 'timer'] else int(h >= n - k) if f in ['reflect', 'hysteresis'] else 0
                    w = dict(family=f, permutation=p, level=group, params=[n, k, steps], init=[x, h, 0], tape=key)
                    if group == 8:
                        m = 2 + i % 4
                        w['init'] = [0, 0, 0]
                        w['mealy'] = [[[r.randrange(2), r.randrange(m)] for u in range(4)] for s in range(m)]
                    if not collision(w):
                        continue
                    sig = sha(enc([x, trace(w, FIXED)]))
                    if sig in signatures:
                        continue
                    signatures.add(sig)
                    w['id'] = sha(enc(w))[:20]
                    out.append(w)
                    break
                else:
                    raise RuntimeError('sampling')
    rand(seed).shuffle(out)
    return out
