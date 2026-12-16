"""Phase32 fair experiment: A baseline Phase28 Active, B expanded search on baseline evidence, C + history probes."""
from __future__ import annotations
import argparse, hashlib, json, multiprocessing as mp, sys, time, traceback
from collections import Counter, defaultdict
from pathlib import Path
from phase28.bench import worlds
from phase32.discovery import run_baseline_active, run_arm_b, run_arm_c, rollout_model, LABELS
from phase32.env import EvalEnv
from phase32.oracle import audit_pool

TARGET_FAMILIES = ('cooldown_latch', 'delay_window', 'alternate_bounds')

def _digest(x): return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:20]

def _late_tick(world, z, u):
    # First 101 transitions always output 0 for every action. Step 102 is the first divergence.
    t = z[1] + 1
    x = 1 if (t == world['limit'] and world['variant'] == 'A') else 0
    return (x, t, 0)

def late_trigger_worlds():
    out = []
    for i in range(2):
        for v in ('A', 'B'):
            out.append({'id': f'phase32-late-102-{i}-{v}', 'family': 'late_trigger_pair', 'level': 20,
                        'phase32_control': True, 'limit': 102, 'variant': v, 'params': [11, 2, 1], 'init': [0, 0, 0],
                        'permutation': [0, 1, 2, 3], 'tape': f'phase32-late-pair-{i}', 'pair_index': i})
    return out

def _late_pair_tick(world, z, u): return _late_tick(world, z, u)

def fresh_target_worlds(seeds=('phase32-fresh-final-v1', 'phase32-fresh-final-v2'), per_family=50):
    avoid = {w['id'] for _, cases in worlds.suites().items() for w in cases}
    avoid |= {worlds.signature(w) for _, cases in worlds.suites().items() for w in cases}
    picked = {f: [] for f in TARGET_FAMILIES}
    for seed in seeds:
        cases = worlds.gen(seed)
        for f in TARGET_FAMILIES:
            for w in cases:
                if w['family'] != f: continue
                if w['id'] in avoid or worlds.signature(w) in avoid: continue
                avoid.add(w['id']); avoid.add(worlds.signature(w)); picked[f].append(w)
                if len(picked[f]) >= per_family: break
    out = []
    for f in TARGET_FAMILIES: out.extend(picked[f][:per_family])
    return out

def _metrics(preds, truth, h):
    answered = sum(len(p[:h]) for p in preds); wrong = 0
    for p, y in zip(preds, truth):
        for a, b in zip(p[:h], y[:h]):
            if a != b: wrong += 1
    exact = all(p[:h] == y[:h] for p, y in zip(preds, truth))
    return {'answered': answered, 'wrong': wrong, 'exact': int(exact),
            'coverage_pct': round(100*answered/(2*h), 4), 'error_pct_answered': round(100*wrong/answered, 4) if answered else None}

def run_world(world, subset):
    rec = {'id': world['id'], 'family': world['family'], 'level': world.get('level'), 'subset': subset,
           'late_control': bool(world.get('phase32_control'))}
    tickfn = _late_pair_tick if world.get('phase32_control') else None
    tapes = worlds.W.tapes(world)
    if tickfn is None: truth = [worlds.trace(world, t) for t in tapes]
    else:
        truth = []
        for t in tapes:
            z = tuple(world['init']); ys = []
            for a in t:
                z = tickfn(world, z, a); ys.append(z[0])
            truth.append(ys)
    rec['truth_digest'] = _digest(truth); rec['tapes_digest'] = _digest(tapes)
    # Arm A unchanged Phase28 Active
    try:
        envA, resA, cpuA = run_baseline_active(world, tickfn=tickfn, strict=False)
        predsA = [list(resA.rollout(LABELS[a] for a in tape)) for tape in tapes]
        poolA = list(getattr(resA, 'candidates', ()))
        selA = resA.model.descriptor if getattr(resA, 'model', None) is not None else None
        auditA = audit_pool(world, poolA, selA, tapes, truth, tickfn or worlds.tick)
        rec['A'] = {'status': resA.status, 'reason': resA.reason, 'actions': len(envA.edges), 'cpu_s': round(cpuA, 4),
                    'evidence_digest': _digest(envA.edges), 'pool_size': len(poolA), 'selected_descriptor': selA,
                    'audit': auditA, 'metrics': {'80': _metrics(predsA, truth, 80), '1000': _metrics(predsA, truth, 1000)},
                    'rollout_preds_digest': _digest(predsA), 'search_stats': getattr(resA, 'metrics', {})}
    except Exception as exc:
        rec['A'] = {'status': 'ERROR', 'reason': f'{type(exc).__name__}:{exc}', 'trace': traceback.format_exc()[-1200:],
                    'actions': 0, 'cpu_s': 0, 'metrics': {'80': _metrics([[],[]], truth, 80), '1000': _metrics([[],[]], truth, 1000)},
                    'audit': {'rank': 0, 'available': False, 'selected_correct': False, 'audit_unresolved': False}}
        envA = None; resA = None; predsA = [[], []]
    # Arm B exact baseline evidence replay into expanded search
    try:
        treeB, poolB, statsB, selB, predsB, cpuB = run_arm_b(world, envA, resA, tapes, tickfn=tickfn)
        descsB = [m[2] for m, _ in poolB]
        auditB = audit_pool(world, descsB, selB[2] if selB else None, tapes, truth, tickfn or worlds.tick)
        rec['B'] = {'status': 'PROVISIONAL' if selB else 'UNKNOWN', 'actions': len(envA.edges), 'cpu_s': round(cpuB, 4),
                    'evidence_digest': _digest(envA.edges), 'pool_size': len(poolB), 'selected_descriptor': selB[2] if selB else None,
                    'audit': auditB, 'metrics': {'80': _metrics(predsB, truth, 80), '1000': _metrics(predsB, truth, 1000)},
                    'rollout_preds_digest': _digest(predsB), 'search_stats': statsB, 'candidate_pool_before_suppression': len(poolB)}
    except Exception as exc:
        rec['B'] = {'status': 'ERROR', 'reason': f'{type(exc).__name__}:{exc}', 'trace': traceback.format_exc()[-1200:],
                    'actions': len(envA.edges) if envA else 0, 'cpu_s': 0, 'metrics': {'80': _metrics([[],[]], truth, 80), '1000': _metrics([[],[]], truth, 1000)},
                    'audit': {'rank': 0, 'available': False, 'selected_correct': False, 'audit_unresolved': False}}
    # Arm C new compositional search + history-sensitive probes
    try:
        envC, treeC, poolC, statsC, selC, predsC, probesC, cpuC = run_arm_c(world, tapes, tickfn=tickfn)
        descsC = [m[2] for m, _ in poolC]
        auditC = audit_pool(world, descsC, selC[2] if selC else None, tapes, truth, tickfn or worlds.tick)
        rec['C'] = {'status': 'PROVISIONAL' if selC else 'UNKNOWN', 'actions': len(treeC.edges), 'cpu_s': round(cpuC, 4),
                    'evidence_digest': _digest(treeC.edges), 'pool_size': len(poolC), 'selected_descriptor': selC[2] if selC else None,
                    'audit': auditC, 'metrics': {'80': _metrics(predsC, truth, 80), '1000': _metrics(predsC, truth, 1000)},
                    'rollout_preds_digest': _digest(predsC), 'search_stats': statsC, 'candidate_pool_before_suppression': len(poolC),
                    'probes': probesC}
    except Exception as exc:
        rec['C'] = {'status': 'ERROR', 'reason': f'{type(exc).__name__}:{exc}', 'trace': traceback.format_exc()[-1200:],
                    'actions': 0, 'cpu_s': 0, 'metrics': {'80': _metrics([[],[]], truth, 80), '1000': _metrics([[],[]], truth, 1000)},
                    'audit': {'rank': 0, 'available': False, 'selected_correct': False, 'audit_unresolved': False}}
    return rec

def _job(args):
    world, subset = args
    try: return run_world(world, subset)
    except Exception as exc:
        return {'id': world.get('id'), 'family': world.get('family'), 'subset': subset, 'error': f'{type(exc).__name__}:{exc}',
                'A': {'status': 'ERROR'}, 'B': {'status': 'ERROR'}, 'C': {'status': 'ERROR'}}

def run_subset(name, wlist, out_dir, jobs=4):
    tasks = [(w, name) for w in wlist]; rows = []; t0 = time.time()
    if jobs <= 1:
        for t in tasks: rows.append(_job(t))
    else:
        with mp.get_context('fork').Pool(jobs, maxtasksperchild=25) as pool:
            for r in pool.imap(_job, tasks, chunksize=1):
                rows.append(r)
                if len(rows) % 20 == 0: print(f'{name}: {len(rows)}/{len(tasks)} elapsed={time.time()-t0:.1f}s', flush=True)
    (out_dir / f'{name}.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + '\n')
    return rows, round(time.time()-t0, 2)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', type=Path, required=True); ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--sets', default='historical150,fresh_targets,late_trigger,full840')
    args = ap.parse_args(); args.out.mkdir(parents=True, exist_ok=False)
    hist = worlds.suites(); targets150 = [w for s in ('fresh','repeat') for w in hist[s] if w['family'] in TARGET_FAMILIES]
    sets = {}
    wanted = args.sets.split(',')
    if 'historical150' in wanted: sets['historical150'] = targets150
    if 'fresh_targets' in wanted: sets['fresh_targets'] = fresh_target_worlds()
    if 'late_trigger' in wanted: sets['late_trigger'] = late_trigger_worlds()
    if 'full840' in wanted: sets['full840'] = [w for s in ('fresh','repeat') for w in hist[s]]
    manifest = {'schema': 'phase32_manifest_v1', 'sets': {k: {'n': len(v), 'ids': [w['id'] for w in v]} for k, v in sets.items()},
                'historical_target_ids': [w['id'] for w in targets150], 'fresh_seeds': ['phase32-fresh-final-v1','phase32-fresh-final-v2']}
    (args.out/'manifest.json').write_text(json.dumps(manifest, indent=1))
    summary = {}
    for name, wlist in sets.items():
        rows, elapsed = run_subset(name, wlist, args.out, args.jobs)
        summary[name] = {'n': len(rows), 'elapsed_s': elapsed}; print('DONE', name, summary[name], flush=True)
    (args.out/'run_summary.json').write_text(json.dumps(summary, indent=1))
if __name__ == '__main__': main()
