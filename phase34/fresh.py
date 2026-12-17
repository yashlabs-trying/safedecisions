from __future__ import annotations
from collections import Counter
from pathlib import Path
import json
from phase28.bench import worlds
def existing_worlds():
    suites=worlds.suites(); out=[w for s in ('fresh','repeat') for w in suites[s]]
    # include Phase33 frozen fresh manifest if available
    p=Path('/Users/harshvardhansinghshekhawat/phase33-verifier/reports/phase33-rule-selection/fresh_manifest.json')
    if p.exists(): out.extend(json.loads(p.read_text()).get('worlds',[]))
    return out
def generate_fresh(seeds=('phase34-fresh-mixed-v1','phase34-fresh-mixed-v2'),target=420):
    ex=existing_worlds(); sigs={worlds.signature(w) for w in ex}; ids={w['id'] for w in ex}; out=[]; per={}
    for seed in seeds:
        cases=worlds.gen(seed); kept=skip=0
        for w in cases:
            sig=worlds.signature(w)
            if sig in sigs or w['id'] in ids: skip+=1; continue
            sigs.add(sig); ids.add(w['id']); out.append(w); kept+=1
            if len(out)>=target: break
        per[seed]={'generated':len(cases),'kept':kept,'skipped_overlap':skip}
        if len(out)>=target: break
    meta={'seeds':list(seeds),'target':target,'count':min(len(out),target),'per_seed':per,'family_counts':dict(Counter(w['family'] for w in out[:target])),'level_counts':dict(Counter(str(w['level']) for w in out[:target])),'overlap_checked_against':['phase28_fresh420','phase28_repeat420','phase33_fresh420'],'limitation':'Same Phase28 generators/family mix; no new mechanism families; overlap filtering can shift counts.'}
    return out[:target],meta
