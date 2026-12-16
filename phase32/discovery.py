"""Phase 32 compositional learner, replay arm B and history-sensitive probe arm C."""
from __future__ import annotations
import random, time
from collections import Counter, defaultdict
from phase27.tree import Tree, Empty
from phase28.probes import first as initial_probes
from phase28.bench import worlds as W
from phase28.search import proposals, _checked
from phase27.committee import efsm
from phase27.rules import counters as old_counters
from phase28.discovery import construct_phase28
from phase32.env import EvalEnv
from phase32.compose import fit_compose, complexity as compose_complexity

LABELS = ('a','b','c','d')

class RecordedTree:
    """Evidence tree reconstructed from baseline action/output edges, no query capability."""
    def __init__(self, edges, init_obs, info=None):
        self.edges = [tuple(e) for e in edges]
        self.y = {(): init_obs}
        hist = [()] * (len(self.edges) + 1)
        for i, (p, u, out) in enumerate(self.edges):
            hist[i + 1] = hist[p] + (u,)
            self.y[hist[i + 1]] = out
        self.budget = len(self.edges); self.info = dict(info or {})
    def left(self): return 0

def complexity(desc):
    return compose_complexity(desc)

def evaluate_model(model, tree):
    states = [model[0]]
    try:
        for p, u, y in tree.edges:
            if p >= len(states): return None
            z = model[1](states[p], u)
            if z is None or z[1] != y: return None
            states.append(z[0])
    except Exception:
        return None
    return states

def old_candidate_pool(tree):
    models = []
    models.extend(list(efsm(tree)))
    if not tree.info.get('early'):
        try: models.extend(old_counters(tree))
        except (ValueError, RuntimeError): pass
    else:
        tree.info['old_counters_skipped_early'] = True
    try:
        models.extend(list(proposals(tree)))
    except Exception:
        tree.info['old_proposals_exception'] = True
    # dedupe and deterministic complexity order
    bydesc = {}
    for m in models:
        d = m[2]
        try: key = repr(d)
        except Exception: key = id(d)
        bydesc.setdefault(key, m)
    ordered = sorted(bydesc.values(), key=lambda m: (phase28_old_complexity(m[2]), repr(m[2])))
    checked = _checked(ordered, tree)
    return [m for m, _ in checked]

def phase28_old_complexity(desc):
    from phase28.programs import complexity as old
    return old((None, None, desc))

def build_pool(tree):
    t0 = time.perf_counter(); stats = {}
    cstats = {}
    comp_models = list(fit_compose(tree, stats=cstats))
    old_models = old_candidate_pool(tree)
    bydesc = {}
    for m in old_models + comp_models:
        bydesc.setdefault(repr(m[2]), m)
    merged = sorted(bydesc.values(), key=lambda m: (complexity(m[2]), repr(m[2])))
    pool = []; pruned_states = 0
    for m in merged:
        states = evaluate_model(m, tree)
        if states is not None: pool.append((m, states))
        else: pruned_states += 1
    stats.update({
        'old_retained': len(old_models), 'compose_searched_candidates': cstats.get('searched_candidates', 0),
        'compose_schema_matches': cstats.get('schema_matches', {}), 'compose_retained': len(comp_models),
        'compose_pruned': cstats.get('searched_candidates', 0) - sum(cstats.get('schema_matches', {}).values()),
        'compose_truncated': bool(cstats.get('truncated')), 'truncated': bool(cstats.get('truncated')),
        'pool_size': len(pool), 'state_pruned': pruned_states, 'pool_build_elapsed_s': round(time.perf_counter()-t0, 4),
        'original_descriptors': len(old_models), 'added_candidates_retained': len(comp_models)})
    return pool, stats

def select_pool(pool):
    return pool[0][0] if pool else None

def rollout_model(model, tapes):
    if model is None: return [[], []]
    mem0, step = model[0], model[1]
    out_all = []
    for tape in tapes:
        state = mem0; out = []
        for a in tape:
            try:
                z = step(state, a)
            except Exception:
                break
            if z is None: break
            state, val = z
            if not isinstance(val, int) or not (0 <= val < 2**53): break
            out.append(val)
        out_all.append(out)
    return out_all

def run_baseline_active(world, tickfn=None, strict=False):
    """Arm A unchanged: Phase28 Active learner with 100 real actions."""
    env = EvalEnv(world, tickfn); t0 = time.process_time()
    result = construct_phase28(env, 'opaque', mode='active', strict=strict, action_budget=100)
    env.closed = True
    cpu = time.process_time() - t0
    return env, result, cpu

def run_arm_b(world, envA, resultA, tapes, tickfn=None):
    """Arm B: exact baseline evidence replayed into expanded candidate search; no new actions."""
    t0 = time.process_time()
    tree = RecordedTree(envA.edges, envA.nodes[0][0], info=getattr(resultA, 'metrics', {}))
    # original candidates must remain available; regenerate on identical evidence
    pool, stats = build_pool(tree)
    selected = select_pool(pool)
    preds = rollout_model(selected, tapes)
    cpu = time.process_time() - t0
    return tree, pool, stats, selected, preds, cpu

def _path_missing(tree, prefix, word):
    p = prefix; missing = set()
    for a in word:
        p = p + (a,)
        if p not in tree.y: missing.add(p)
    return missing

def _sample_histories(tree, rng, limit=28):
    groups = defaultdict(list)
    for h, o in tree.y.items(): groups[o].append(h)
    out = {}
    for o, hs in groups.items():
        hs = sorted(hs, key=lambda h: (len(h), h))
        if len(hs) > limit:
            pick = set(hs[:4] + hs[-4:])
            step = max(1, (len(hs)-1)//(limit-8))
            pick.update(hs[::step])
            hs = sorted(pick)[:limit]
        out[o] = hs
    return out

def _route_score(p, q):
    s = 0
    if p and q and p[-1] != q[-1]: s += 3
    if len(p) != len(q): s += 1
    if (p and q and p[0] != q[0]): s += 1
    if not (p[:len(q)] == q or q[:len(p)] == p): s += 1
    return s

def _candidate_pairs(tree, rng):
    groups = _sample_histories(tree, rng)
    pairs = []
    for o, hs in groups.items():
        if len(hs) < 2: continue
        # include deterministic subsets; keep top by route score
        cand = []
        for i in range(len(hs)):
            for j in range(i+1, len(hs)):
                p, q = hs[i], hs[j]
                cand.append((_route_score(p, q), p, q))
        cand.sort(key=lambda z: (-z[0], len(z[1])+len(z[2]), repr(z[1]), repr(z[2])))
        pairs.extend([(p, q) for _, p, q in cand[:12]])
    pairs.sort(key=lambda z: (-_route_score(z[0], z[1]), len(z[0])+len(z[1]), repr(z[0]), repr(z[1])))
    return pairs[:24]

_WORDS = ([(a,) for a in range(4)] + [(a,b) for a in range(4) for b in range(4)] +
          [(a,)*3 for a in range(4)] + [(0,1,0),(1,2,1),(2,3,2),(3,0,3)])

def _sim_word(model, states, node, word):
    st = states[node]; preds = []
    try:
        for a in word:
            z = model[1](st, a)
            if z is None: return None
            st, y = z; preds.append(y)
    except Exception:
        return None
    return tuple(preds)

def choose_probe(tree, pool, rng, probe_state):
    """History-sensitive probe: two observed histories with same visible output and a
    short suffix from both. If surviving candidates disagree, maximize disagreement per
    new real action; otherwise challenge the shared prediction on different routes."""
    left = tree.left()
    if left <= 0: return None
    pairs = _candidate_pairs(tree, rng)
    if not pairs:
        return ('fallback', None, None, {'reason': 'no_equal_observation_pair'})
    sample_models = [p[0] for p in pool] if len(pool) <= 10 else [pool[0][0]] + [pool[i][0] for i in rng.sample(range(1, len(pool)), 9)]
    sample_states = [p[1] for p in pool[:len(sample_models)]] if len(pool) <= 10 else None
    # Need matching states for sampled models; rebuild pool sample entries by index
    if len(pool) > 10:
        idxs = [0] + rng.sample(range(1, len(pool)), 9); sample_entries = [pool[i] for i in idxs]
    else: sample_entries = pool
    best = None
    for p, q in pairs:
        for word in _WORDS:
            miss = _path_missing(tree, p, word)
            if q != p: miss |= _path_missing(tree, q, word)
            cost = len(miss)
            if cost <= 0 or cost > left: continue
            if len(pool) >= 2:
                sigs = []
                for model, states in sample_entries:
                    sp = _sim_word(model, states, tree.node[p], word)
                    sq = _sim_word(model, states, tree.node[q], word) if q != p else sp
                    sigs.append((sp, sq))
                counts = Counter(sigs); m = len(sigs)
                gain = (m*m - sum(c*c for c in counts.values())) / cost
                if len(counts) > 1:
                    key = (gain, -cost, _route_score(p, q), -len(word))
                    if best is None or key > best[0]:
                        best = (key, p, q, word, {'reason': 'candidate_disagreement_probe', 'distinct_signatures': len(counts), 'samples': m, 'cost': cost, 'route_score': _route_score(p, q)})
            else:
                # no model disagreement (single survivor or empty pool): challenge shared assumption
                # prefer equal-output histories from different routes and cheap new evidence.
                key = (_route_score(p, q), -cost, -len(word), -len(p)-len(q))
                if best is None or key > best[0]:
                    best = (key, p, q, word, {'reason': 'shared_assumption_or_empty_pool_probe', 'pool_size': len(pool), 'cost': cost, 'route_score': _route_score(p, q)})
    if best is None:
        return ('fallback', None, None, {'reason': 'no_feasible_equal_observation_probe'})
    _, p, q, word, info = best
    return ('probe', p, q, word, info)

def _fallback_probe(tree, rng):
    if tree.left() <= 0: return None
    histories = list(tree.y)
    for _ in range(100):
        p = histories[rng.randrange(len(histories))] if histories else ()
        a = rng.randrange(4)
        if p + (a,) not in tree.y: return p, (a,)
    # pick any frontier deterministically
    for p in histories:
        for a in range(4):
            if p + (a,) not in tree.y: return p, (a,)
    return None

def _filter_pool(pool, tree, old_len):
    if old_len == len(tree.edges): return pool
    new = []
    for model, states in pool:
        st = list(states); ok = True
        for j in range(old_len, len(tree.edges)):
            p, u, y = tree.edges[j]
            if p >= len(st): ok = False; break
            z = model[1](st[p], u)
            if z is None or z[1] != y: ok = False; break
            st.append(z[0])
        if ok: new.append((model, st))
    return new

def run_arm_c(world, tapes, tickfn=None):
    """Arm C: new compositional search + history-sensitive probes within 100 real actions.
    Shares the generic Phase28 initial fixed experiment prefix, then uses equal-output
    history pairs/suffixes selected by the deterministic Phase32 probe policy."""
    t0 = time.process_time(); env = EvalEnv(world, tickfn)
    handles = [env.initial()]; observations = [env.observe_state(handles[0])[0]]
    def query(parent, action):
        label = env.labels()[action]
        handle, accepted = env.try_step(handles[parent], label)
        if not accepted: raise RuntimeError('rejected_action')
        y = env.observe_state(handle)[0]
        handles.append(handle); observations.append(y)
        return y
    tree = Tree(observations[0], query, 100); tree.info = {}
    initial_edges = 0; probes = []; fallback_count = 0
    try:
        initial_probes(tree)
    except Empty:
        pass
    initial_edges = len(tree.edges)
    prefix_pool, prefix_stats = build_pool(tree)
    pool = prefix_pool
    rng = random.Random(3232)
    while tree.left() > 0:
        before_edges = len(tree.edges)
        choice = choose_probe(tree, pool, rng, None)
        if choice is None:
            fb = _fallback_probe(tree, rng)
            if fb is None: break
            p, word = fb; tree.get(p + word); fallback_count += 1
            pool = _filter_pool(pool, tree, before_edges)
            probes.append({'kind': 'fallback', 'prefix': list(p), 'word': list(word), 'new_edges': len(tree.edges)-before_edges, 'reason': {'reason': 'no_feasible_probe'}, 'pool_size_before': len(pool)})
            continue
        if choice[0] == 'fallback':
            fb = _fallback_probe(tree, rng)
            if fb is None: break
            p, word = fb; tree.get(p + word); fallback_count += 1
            pool = _filter_pool(pool, tree, before_edges)
            probes.append({'kind': 'fallback', 'prefix': list(p), 'word': list(word), 'new_edges': len(tree.edges)-before_edges, 'reason': choice[3], 'pool_size_before': len(pool)})
            continue
        _, p, q, word, info = choice
        before_pool = len(pool)
        tree.get(p + word)
        if q != p: tree.get(q + word)
        new_edges = len(tree.edges) - before_edges
        pool = _filter_pool(pool, tree, before_edges)
        probes.append({'kind': 'history_probe', 'history_p': list(p), 'history_q': list(q), 'word': list(word),
                       'new_edges': new_edges, 'reason': info, 'pool_size_before': before_pool, 'pool_size_after': len(pool)})
    probes_total_actions = len(tree.edges) - initial_edges
    final_refit = False; final_stats = prefix_stats
    if (not pool) or prefix_stats.get('truncated'):
        pool, final_stats = build_pool(tree); final_refit = True
    selected = select_pool(pool)
    preds = rollout_model(selected, tapes)
    cpu = time.process_time() - t0
    stats = {'initial_probes_edges': initial_edges, 'probe_actions': probes_total_actions,
             'fallback_probes': fallback_count, 'probe_count': len(probes), 'refit_on_final_evidence': final_refit,
             'prefix_pool_size': len(prefix_pool), 'final_pool_size': len(pool),
             'prefix_stats': prefix_stats, 'final_stats': final_stats, 'truncated': bool(final_stats.get('truncated')) or bool(prefix_stats.get('truncated')),
             'all_agree_or_empty_probes': sum(1 for x in probes if x.get('reason', {}).get('reason') == 'shared_assumption_or_empty_pool_probe'),
             'disagreement_probes': sum(1 for x in probes if x.get('reason', {}).get('reason') == 'candidate_disagreement_probe')}
    env.closed = True
    return env, tree, pool, stats, selected, preds, probes, cpu
