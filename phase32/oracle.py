"""Evaluator-only independent descriptor interpreter and reachable-pair equivalence audit.
Never imported by phase32.discovery/compose."""
from __future__ import annotations
from collections import deque
from phase28.bench.oracle import decode as decode_old

def decode_compose_independent(desc, init):
    _, inter, perm, n, k, b, c, iflag, ic = desc
    # Written independently from compose.make_step using explicit transition tables.
    if inter == 0:
        mem = (int(iflag), int(ic))
        def step(state, u):
            f, cd = state
            r = perm[u]
            if cd > 0:
                cd = cd - 1
            else:
                if r == 0:
                    f = 1 - f; cd = int(k)
                elif r == 1: f = 0
                elif r == 2: f = 1
            return ((f, cd), f if r == 3 else 0)
        return mem, step
    if inter == 1:
        mem = (int(iflag), int(ic))
        def step(state, u):
            f, cc = state
            r = perm[u]
            if r == 0: cc = cc + 1
            elif r == 1: cc = cc + int(b)
            elif r == 2: cc = cc - 2
            else: cc = 0
            cc = cc % int(n)
            out = f
            nf = 1 if cc < int(k) else 0
            return ((nf, cc), out)
        return mem, step
    if inter == 2:
        mem = (int(iflag), int(ic))
        def step(state, u):
            f, cc = state
            r = perm[u]
            if r == 3: f = 1 - f
            if r == 0: cc = cc + 1
            elif r == 1: cc = cc + int(b)
            elif r == 2: cc = 0
            lim = int(n) + (int(c) if f else 0)
            cc = cc % lim
            return ((f, cc), 1 if cc < int(k) else 0)
        return mem, step
    raise ValueError(inter)

def decode(desc, init):
    if isinstance(desc, tuple) and desc and desc[0] == 'compose':
        return decode_compose_independent(desc, init)
    return decode_old(desc, init)

def audit_pool(world, descriptors, selected_desc, tapes, truth, tickfn, *, max_candidates=2000, max_pairs=50000, time_limit=1.0):
    """Independent post-freeze audit. One candidate's exhaustive reachable pair check is
    expensive; candidates failing either open-loop tape are rejected quickly; passing
    sampled tapes alone never establishes equivalence. Caps return UNRESOLVED."""
    import time
    t0 = time.perf_counter(); init_obs = world['init'][0]
    rank = 0; audited = 0; unresolved = False; selected_correct = False
    # ensure selected first if present
    ordered = []
    if selected_desc is not None: ordered.append(selected_desc)
    for d in descriptors:
        if d != selected_desc: ordered.append(d)
    for idx, desc in enumerate(ordered, 1):
        if audited >= max_candidates or time.perf_counter() - t0 > time_limit:
            unresolved = True; break
        try:
            memory, step = decode(desc, init_obs)
        except Exception:
            audited += 1; continue
        # quick reject on scored trajectories: a mismatched forecaster cannot be equivalent.
        bad_prefix = False
        for tape, ytrue in zip(tapes, truth):
            state = memory
            for a, y in zip(tape, ytrue):
                try:
                    state, out = step(state, a)
                except Exception:
                    bad_prefix = True; break
                if out != y: bad_prefix = True; break
            if bad_prefix: break
        if bad_prefix:
            audited += 1; continue
        # reachable pair equivalence from reset
        real0 = tuple(world['init']); start = (real0, memory)
        q = deque([start]); seen = {start}; cap_hit = False; mismatch = False
        while q and not mismatch:
            real, mem = q.popleft()
            for a in range(4):
                rn = tickfn(world, real, a)
                try: nm, out = step(mem, a)
                except Exception: mismatch = True; break
                if out != rn[0] or not (isinstance(out, int) and 0 <= out < 2**53):
                    mismatch = True; break
                pair = (rn, nm)
                try: hash(pair)
                except Exception: cap_hit = True; q.clear(); break
                if pair not in seen:
                    seen.add(pair); q.append(pair)
                    if len(seen) > max_pairs:
                        cap_hit = True; q.clear(); break
        audited += 1
        if mismatch: continue
        if cap_hit:
            unresolved = True; continue
        rank = idx; break
    selected_correct = bool(rank == 1)
    return {'rank': rank, 'available': rank > 0, 'selected_correct': selected_correct,
            'audited_candidates': audited, 'audit_unresolved': unresolved,
            'audit_elapsed_s': round(time.perf_counter() - t0, 4)}
