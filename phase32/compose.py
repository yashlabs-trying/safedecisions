"""Generic two-component compositional rule grammar for Phase 32."""
from __future__ import annotations
from itertools import permutations
from math import log2
import numpy as np

PERMS = tuple(permutations(range(4)))
SCHEMAS = (0, 1, 2)
N_MIN, N_MAX = 9, 36
K_MIN, K_MAX = 1, 8
B_MIN, B_MAX = 1, 4
C_MIN, C_MAX = 1, 4
COOLDOWN_INIT_MAX = 8

def make_step(desc):
    _, inter, perm, n, k, b, c, _if, _ic = desc
    if inter == 0:
        def step(mem, action):
            flag, cd = mem
            role = perm[action]
            if cd > 0:
                cd -= 1
            else:
                if role == 0:
                    flag = 1 - flag; cd = k
                elif role == 1:
                    flag = 0
                elif role == 2:
                    flag = 1
            return ((flag, cd), flag if role == 3 else 0)
    elif inter == 1:
        def step(mem, action):
            flag, counter = mem
            role = perm[action]
            if role == 0: counter = counter + 1
            elif role == 1: counter = counter + b
            elif role == 2: counter = counter - 2
            else: counter = 0
            counter %= n
            out = flag
            flag = 1 if counter < k else 0
            return ((flag, counter), out)
    elif inter == 2:
        def step(mem, action):
            flag, counter = mem
            role = perm[action]
            if role == 3:
                flag = 1 - flag
            if role == 0: counter = counter + 1
            elif role == 1: counter = counter + b
            elif role == 2: counter = 0
            bound = n + c if flag else n
            counter %= bound
            out = 1 if counter < k else 0
            return ((flag, counter), out)
    else:
        raise ValueError(inter)
    return step

def make_candidate(desc):
    _, inter, perm, n, k, b, c, init_flag, init_counter = desc
    return ((init_flag, init_counter), make_step(desc), desc)

def complexity(desc):
    if not desc or desc[0] != 'compose':
        from phase28.programs import complexity as old_complexity
        return old_complexity((None, None, desc))
    _, inter, perm, n, k, b, c, _if, _ic = desc
    return 12 + inter * 2 + int(log2(max(1, n))) + int(log2(max(1, k))) + (b > 1) + (c > 1)

def _build_grid(inter):
    cols = []
    for pidx in range(len(PERMS)):
        if inter == 0:
            ks = np.arange(K_MIN, K_MAX + 1, dtype=np.uint8)
            iflags = np.arange(0, 2, dtype=np.uint8)
            ics = np.arange(0, COOLDOWN_INIT_MAX + 1, dtype=np.uint8)
            K, F, I = np.meshgrid(ks, iflags, ics, indexing='ij')
            K = K.ravel(); F = F.ravel(); I = I.ravel(); z = np.zeros_like(K, dtype=np.uint8)
            cols.append((np.full_like(K, pidx), z, K, z, z, z, F, I))
        elif inter == 1:
            for n in range(N_MIN, N_MAX + 1):
                ks = np.arange(K_MIN, K_MAX + 1, dtype=np.uint8)
                bs = np.arange(B_MIN, B_MAX + 1, dtype=np.uint8)
                ics = np.arange(0, n, dtype=np.uint8)
                iflags = np.arange(0, 2, dtype=np.uint8)
                K, B, I, F = np.meshgrid(ks, bs, ics, iflags, indexing='ij')
                K = K.ravel(); B = B.ravel(); I = I.ravel(); F = F.ravel(); z = np.zeros_like(K, dtype=np.uint8)
                cols.append((np.full_like(K, pidx), np.full_like(K, n), K, B, z, z, F, I))
        else:
            for n in range(N_MIN, N_MAX + 1):
                ks = np.arange(K_MIN, K_MAX + 1, dtype=np.uint8)
                bs = np.arange(B_MIN, B_MAX + 1, dtype=np.uint8)
                cs = np.arange(C_MIN, C_MAX + 1, dtype=np.uint8)
                ics = np.arange(0, n, dtype=np.uint8)
                iflags = np.arange(0, 2, dtype=np.uint8)
                K, B, C, I, F = np.meshgrid(ks, bs, cs, ics, iflags, indexing='ij')
                K = K.ravel(); B = B.ravel(); C = C.ravel(); I = I.ravel(); F = F.ravel(); z = np.zeros_like(K, dtype=np.uint8)
                cols.append((np.full_like(K, pidx), np.full_like(K, n), K, B, C, z, F, I))
    return tuple(np.concatenate([c[j] for c in cols]) for j in range(8))

_GRIDS = {}
def grids():
    if not _GRIDS:
        for inter in SCHEMAS: _GRIDS[inter] = _build_grid(inter)
    return _GRIDS
_PERM_ARRAY = np.array(PERMS, dtype=np.uint8)

def fit_compose(tree, *, chunk=50000, max_survivors=20000, stats=None, only_schemas=None):
    """Exhaustively filter bounded generic compositions against all tree edges."""
    edges = tree.edges; node_count = len(edges) + 1
    if stats is None: stats = {}
    stats.setdefault('searched_candidates', 0); stats.setdefault('survivors', 0); stats.setdefault('truncated', False)
    stats.setdefault('schema_matches', {})
    results = []; G = grids(); schemas = SCHEMAS if only_schemas is None else tuple(only_schemas)
    for inter in schemas:
        arrays = G[inter]; total = len(arrays[0]); stats['searched_candidates'] += int(total)
        matched_count = 0; kept = 0
        for start in range(0, total, chunk):
            end = min(total, start + chunk); B = end - start
            pidx = arrays[0][start:end].copy(); n_a = arrays[1][start:end]; k_a = arrays[2][start:end]
            b_a = arrays[3][start:end]; c_a = arrays[4][start:end]; if_a = arrays[6][start:end]; ic_a = arrays[7][start:end]
            roles = _PERM_ARRAY[pidx].copy()
            flags = np.zeros((B, node_count), dtype=np.uint8); counters = np.zeros((B, node_count), dtype=np.uint8)
            flags[:, 0] = if_a; counters[:, 0] = ic_a
            for ei, (p, u, yobs) in enumerate(edges, 1):
                rows = flags.shape[0]
                if rows == 0: break
                f = flags[:, p].copy(); c = counters[:, p].copy(); role = roles[:, u]
                ka = k_a; na = n_a; ba = b_a; ca = c_a
                if inter == 0:
                    new_f = f.copy(); new_c = c.copy()
                    active = new_c > 0
                    new_c[active] -= 1
                    idle = ~active
                    r = role[idle]; fi = new_f[idle]
                    m0 = r == 0; m1 = r == 1; m2 = r == 2
                    fi = np.where(m0, 1 - fi, np.where(m1, 0, np.where(m2, 1, fi)))
                    new_f[idle] = fi
                    new_c[idle] = np.where(m0, ka[idle], new_c[idle])
                    out = np.where(role == 3, new_f, 0)
                elif inter == 1:
                    r = role
                    delta = np.where(r == 0, 1, np.where(r == 1, ba, np.where(r == 2, -2, 0))).astype(np.int32)
                    base = np.where(r == 3, 0, c.astype(np.int32) + delta)
                    new_c = (base % na.astype(np.int32)).astype(np.uint8)
                    out = f
                    new_f = (new_c < ka).astype(np.uint8)
                else:
                    new_f = np.where(role == 3, 1 - f, f)
                    r = role
                    delta = np.where(r == 0, 1, np.where(r == 1, ba, 0)).astype(np.int32)
                    base = np.where(r == 2, 0, c.astype(np.int32) + delta)
                    bound = np.where(new_f == 1, na.astype(np.int32) + ca.astype(np.int32), na.astype(np.int32))
                    new_c = (base % bound).astype(np.uint8)
                    out = (new_c < ka).astype(np.uint8)
                keep = (out == yobs)
                if not np.any(keep):
                    flags = flags[:0]; break
                flags = flags[keep]; counters = counters[keep]; roles = roles[keep]
                pidx = pidx[keep]; n_a = n_a[keep]; k_a = k_a[keep]; b_a = b_a[keep]; c_a = c_a[keep]; if_a = if_a[keep]; ic_a = ic_a[keep]
                flags[:, ei] = new_f[keep]; counters[:, ei] = new_c[keep]
            rows = flags.shape[0]
            if rows:
                matched_count += rows
                for j in range(rows):
                    if kept >= max_survivors:
                        stats['truncated'] = True; continue
                    desc = ('compose', inter, PERMS[int(pidx[j])], int(n_a[j]), int(k_a[j]), int(b_a[j]), int(c_a[j]), int(if_a[j]), int(ic_a[j]))
                    results.append(make_candidate(desc)); kept += 1
        stats['schema_matches'][inter] = matched_count
    results.sort(key=lambda m: (complexity(m[2]), repr(m[2])))
    stats['survivors'] = len(results); stats['truncated'] = stats['truncated'] or (stats['survivors'] >= max_survivors)
    return tuple(results)
