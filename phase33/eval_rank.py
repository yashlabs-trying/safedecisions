import json, multiprocessing as mp, time
from collections import Counter, defaultdict
from pathlib import Path
from phase28.bench import worlds
from phase32.discovery import run_baseline_active, run_arm_b, complexity, LABELS
from phase32.oracle import decode
from phase33.audit54 import is_equiv
RAW=Path('/Users/harshvardhansinghshekhawat/phase32-verifier/reports/phase32-compositional-rule-discovery/raw/final')
def job(w):
    env,res,_=run_baseline_active(w); tapes=worlds.W.tapes(w); truth=[worlds.trace(w,t) for t in tapes]
    tree,pool,stats,sel,preds,cpu=run_arm_b(w,env,res,tapes)
    items=[]
    for rank,(m,states) in enumerate(pool):
        d=m[2]; eq,unres=is_equiv(w,d,truth,tapes)
        items.append({'d':d,'rank':rank,'correct':bool(eq),'kind':d[0],'complexity':complexity(d),'states':states})
    return w['id'],w['family'],items
def policy_choice(items,policy):
    if policy=='orig': return items[0]
    if policy=='prefer_compose': return sorted(items,key=lambda x:(0 if x['kind']=='compose' else 1, x['rank']))[0]
    if policy=='prefer_old': return sorted(items,key=lambda x:(0 if x['kind']!='compose' else 1, x['rank']))[0]
    if policy=='reverse_complexity': return sorted(items,key=lambda x:(-x['complexity'],x['rank']))[0]
    if policy=='compose_revcomp': return sorted(items,key=lambda x:(0 if x['kind']=='compose' else 1,-x['complexity'],x['rank']))[0]
    if policy=='old_revcomp': return sorted(items,key=lambda x:(0 if x['kind']!='compose' else 1,-x['complexity'],x['rank']))[0]
    if policy=='majority_behavior':
        # approximate behavioral equivalence by predicted outputs on public length<=2 words from root
        words=[(a,) for a in range(4)]+[(a,b) for a in range(4) for b in range(4)]
        groups=defaultdict(list)
        for x in items:
            sig=[]
            for wd in words:
                st=x['states'][0]; out=[]
                for a in wd:
                    z=x['d']; step=_step_from_desc(x['d']); st2,o=step(st,a); st=st2; out.append(o)
                sig.append(tuple(out))
            groups[tuple(sig)].append(x)
        # largest class, then best rank
        best=max(groups.values(),key=lambda g:(len(g),-g[0]['rank']))
        return sorted(best,key=lambda x:x['rank'])[0]
    raise ValueError(policy)
def _step_from_desc(d):
    from phase32.oracle import decode
    # cache per desc string
    mem,step=decode(d,0); return step
def main():
    rows=[json.loads(l) for l in (RAW/'historical150.jsonl').read_text().splitlines()]
    allw={w['id']:w for s in ['fresh','repeat'] for w in worlds.suites()[s]}
    # only run worlds where B selected wrong or correct: all 150
    jobs=[allw[r['id']] for r in rows]
    t0=time.time(); results=[]
    with mp.get_context('fork').Pool(4,maxtasksperchild=20) as pool:
        for x in pool.imap_unordered(job,jobs,chunksize=2):
            results.append(x); print('rank',len(results),'/',len(jobs),round(time.time()-t0,1),flush=True)
    policies=['orig','prefer_compose','prefer_old','reverse_complexity','compose_revcomp','old_revcomp']
    out={'worlds':len(results),'policies':{}}
    raw_by_id={r['id']:r for r in rows}
    orig_correct_map={}
    for wid,fam,items in results:
        # only consider worlds wrong selected per raw for fixes/losses
        orig_correct_map[wid]=items[0]['correct']
    for pol in policies:
        sel=[]; avail=[]; fixes=losses=0; details=[]
        for wid,fam,items in results:
            chosen=policy_choice(items,pol) if pol!='orig' else items[0]
            sel.append(chosen['correct']); avail.append(any(x['correct'] for x in items))
            raw=raw_by_id[wid]
            if not orig_correct_map[wid] and chosen['correct']: fixes+=1
            if orig_correct_map[wid] and not chosen['correct']: losses+=1
            if raw['B']['audit']['selected_correct'] != chosen['correct']:
                details.append((wid,fam,raw['B']['audit']['selected_correct'],chosen['correct'],chosen['kind']))
        out['policies'][pol]={'selected_correct':sum(sel),'available':sum(avail),'fixes_from_54':fixes,'losses_from_96':losses,'changes':len(details),'changes_sample':details[:12]}
    Path('reports/phase33-rule-selection/raw/rank_policy_dev.json').write_text(json.dumps(out,indent=1,default=str))
    print(json.dumps(out['policies'],indent=1))
if __name__=='__main__': main()
