from __future__ import annotations
from collections import Counter
from phase28.bench import worlds
from phase32.experiment import fresh_target_worlds as p32_fresh

def existing_sets():
    suites=worlds.suites()
    worlds_all=[w for s in ('fresh','repeat') for w in suites[s]]
    p32=p32_fresh()
    return worlds_all+p32

def generate_fresh(seeds=('phase33-fresh-mixed-v1','phase33-fresh-mixed-v2'), target=420):
    seen_sigs={worlds.signature(w) for w in existing_sets()}
    seen_ids={w['id'] for w in existing_sets()}
    out=[]; per_seed={}; overlaps={}
    for seed in seeds:
        cases=worlds.gen(seed); kept=skipped=0
        for w in cases:
            sig=worlds.signature(w)
            if sig in seen_sigs or w['id'] in seen_ids:
                skipped+=1; continue
            seen_sigs.add(sig); seen_ids.add(w['id']); out.append(w); kept+=1
            if len(out)>=target: break
        per_seed[seed]={'generated':len(cases),'kept':kept,'skipped_overlap':skipped}
        if len(out)>=target: break
    return out[:target], {'seeds':list(seeds),'target':target,'count':min(len(out),target),'per_seed':per_seed,'family_counts':dict(Counter(w['family'] for w in out[:target])),'level_counts':dict(Counter(str(w['level']) for w in out[:target])),'overlap_checked_against':['phase28_fresh420','phase28_repeat420','phase32_fresh_targets126'],'limitation':'New worlds come from the same Phase28 generator families/seeds; no new mechanism families are added. Overlap filtering can shift exact family counts slightly if overlaps occur.'}
