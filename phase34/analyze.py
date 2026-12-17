from __future__ import annotations
import json, random, sys
from pathlib import Path
from collections import Counter
from phase28.bench import worlds
from phase32.oracle import decode
ARMS=('A','B_one','C_repeat','D_gate','H_hindsight')
def load(p): return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
def stats(rows,arm):
    aa=[r for r in rows if arm in r and r[arm].get('status')!='ERROR']; d={'n':len(aa)}
    if not aa: return d
    d['selected_correct']=sum(r[arm].get('selected_correct',False) for r in aa)
    d['recovered_from_54']=sum((not r['A'].get('selected_correct',False)) and r[arm].get('selected_correct',False) for r in aa)
    d['lost_from_96']=sum(r['A'].get('selected_correct',False) and not r[arm].get('selected_correct',False) for r in aa)
    d['no_candidate']=sum(r[arm].get('selected_descriptor') is None for r in aa)
    d['errors']=sum(1 for r in rows if r.get(arm,{}).get('status')=='ERROR')
    d['abstained80']=sum(r[arm].get('abstained80',False) for r in aa) if arm=='D_gate' else None
    for h in ('80','1000'):
        ans=sum(r[arm]['metrics'][h]['answered'] for r in aa); wr=sum(r[arm]['metrics'][h]['wrong'] for r in aa); ex=sum(r[arm]['metrics'][h]['exact'] for r in aa)
        d[h]={'answered':ans,'wrong':wr,'exact':ex,'coverage_pct':round(100*ans/(2*int(h)*len(aa)),4),'error_pct_answered':round(100*wr/ans,4) if ans else None}
    d['actions']={'mean':round(sum(r[arm].get('actions',0) for r in aa)/len(aa),2),'max':max(r[arm].get('actions',0) for r in aa),'all_leq100':all(r[arm].get('actions',0)<=100 for r in aa)}
    d['cpu_s']={'mean':round(sum(r[arm].get('cpu_s',0) for r in aa)/len(aa),4),'max':max(r[arm].get('cpu_s',0) for r in aa),'sum':round(sum(r[arm].get('cpu_s',0) for r in aa),2)}
    d['timeouts']=sum(r[arm].get('status')=='TIMEOUT' for r in aa)
    if isinstance(arm,str) and arm in ('C_repeat','H_hindsight'):
        d['experiments_dist']=Counter(min(r[arm].get('stats',{}).get('experiments_executed',0),5) for r in aa)
    return d
def paired_exact(rows,base,arm,h=80):
    vals=[]; gains=losses=0
    for r in rows:
        if base not in r or arm not in r or 'metrics' not in r.get(base,{}) or 'metrics' not in r.get(arm,{}): continue
        b=r[base]['metrics'][str(h)]['exact']; a=r[arm]['metrics'][str(h)]['exact']
        vals.append(a-b); gains+=int(not b and a); losses+=int(b and not a)
    if not vals: return None
    rng=random.Random(3434); boots=[]
    for _ in range(4000):
        s=0.0
        for _ in range(len(vals)): s+=vals[rng.randrange(len(vals))]
        boots.append(s/len(vals))
    boots.sort()
    return {'worlds':len(vals),'gains':gains,'losses':losses,'mean_diff':round(sum(vals)/len(vals),4),'ci95':[round(boots[int(.025*len(boots))],4),round(boots[int(.975*len(boots))-1],4)]}
def pred_desc(world,desc):
    if desc is None: return [[],[]]
    if isinstance(desc,list): desc=tuple(desc)
    mem,step=decode(desc,world['init'][0]); tapes=worlds.W.tapes(world); outs=[]
    for t in tapes:
        st=mem; o=[]
        for a in t:
            z=step(st,a)
            if z is None: break
            st,y=z; o.append(y)
        outs.append(o)
    return outs
def matched(rows,wmap,base='A',arm='C_repeat',h=80):
    vals=[]; mb=ma=kk=0; worlds_c=0
    for r in rows:
        w=wmap.get(r['id'])
        if w is None: continue
        pb=pred_desc(w,r[base].get('selected_descriptor')); pa=pred_desc(w,r[arm].get('selected_descriptor'))
        tapes=worlds.W.tapes(w); truth=[worlds.trace(w,t) for t in tapes]
        wb=wa=k=0
        for tb,ta,yt in zip(pb,pa,truth):
            n=min(len(tb),len(ta),h)
            wb+=sum(1 for i in range(n) if tb[i]!=yt[i]); wa+=sum(1 for i in range(n) if ta[i]!=yt[i]); k+=n
        if k: vals.append(100.0*(wa-wb)/k); mb+=wb; ma+=wa; kk+=k; worlds_c+=1
    if not vals: return None
    rng=random.Random(3434); boots=[]
    for _ in range(4000):
        s=0.0
        for _ in range(len(vals)): s+=vals[rng.randrange(len(vals))]
        boots.append(s/len(vals))
    boots.sort()
    return {'worlds':worlds_c,'matched_answered':kk,'base_wrong':mb,'arm_wrong':ma,'base_error_pct':round(100*mb/kk,4) if kk else None,'arm_error_pct':round(100*ma/kk,4) if kk else None,'mean_diff_pp':round(sum(vals)/len(vals),4),'ci95':[round(boots[int(.025*len(boots))],4),round(boots[int(.975*len(boots))-1],4)]}
def main():
    raw=Path(sys.argv[1]); out=Path(sys.argv[2]); res={'schema':'phase34_analysis_v1','sets':{}}
    for name,p,wlist in [('historical150',raw/'dev'/'historical150.jsonl',None),('fresh_mixed',raw/'fresh'/'fresh_mixed.jsonl','fresh')]:
        if not p.exists(): continue
        rows=load(p); S={'n':len(rows),'arms':{a:stats(rows,a) for a in ARMS}}
        for a in ARMS[1:]:
            S[a+'_vs_A_exact80']=paired_exact(rows,'A',a,80); S[a+'_vs_A_exact1000']=paired_exact(rows,'A',a,1000)
        if wlist=='fresh':
            fm=json.loads(Path('reports/phase34-sequential-elimination/fresh_manifest.json').read_text()); wmap={w['id']:w for w in fm['worlds']}
            S['fresh_meta']={k:fm[k] for k in ['count','per_seed','family_counts','level_counts','overlap_checked_against','limitation']}
            S['primary_matched_C_repeat_vs_A']=matched(rows,wmap,'A','C_repeat')
            S['primary_matched_H_vs_A']=matched(rows,wmap,'A','H_hindsight')
            S['primary_matched_B_one_vs_A']=matched(rows,wmap,'A','B_one')
        res['sets'][name]=S
    # late if exists
    lp=raw/'late'/'late_control.jsonl'
    if lp.exists():
        rows=load(lp); res['sets']['late_control']={'n':len(rows),'arms':{a:stats(rows,a) for a in ARMS}}
    out.write_text(json.dumps(res,indent=1,default=str))
    for name,S in res['sets'].items():
        print('==',name,'n',S['n'])
        for a in ARMS:
            d=S['arms'][a]; print(a,'sel',d.get('selected_correct'),'rec',d.get('recovered_from_54'),'loss',d.get('lost_from_96'),'nocand',d.get('no_candidate'),'abst',d.get('abstained80'),'ex80',d.get('80',{}).get('exact'),'ex1000',d.get('1000',{}).get('exact'),'cov',d.get('80',{}).get('coverage_pct'),'err',d.get('80',{}).get('error_pct_answered'),'ans',d.get('80',{}).get('answered'),'wrong',d.get('80',{}).get('wrong'),'actmax',d.get('actions',{}).get('max'),'cpu',d.get('cpu_s',{}).get('mean'),'errs',d.get('errors'),'exps',d.get('experiments_dist'))
        for k,v in S.items():
            if k.endswith('_vs_A_exact80') or k.endswith('_vs_A_exact1000') or k.startswith('primary_matched'):
                print(k,v)
if __name__=='__main__': main()
