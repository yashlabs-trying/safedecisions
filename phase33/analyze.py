from __future__ import annotations
import json, random, sys
from pathlib import Path
from collections import Counter, defaultdict
from phase28.bench import worlds
from phase32.oracle import decode
ARMS=('A','B','C','D','E')
def load(p): return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
def pm(preds,truth,h):
    ans=sum(len(p[:h]) for p in preds); wr=sum(a!=b for p,y in zip(preds,truth) for a,b in zip(p[:h],y[:h])); ex=all(p[:h]==y[:h] for p,y in zip(preds,truth))
    return ans,wr,int(ex)
def arm_stats(rows,arm):
    aa=[r for r in rows if arm in r and r[arm].get('status')!='ERROR']; d={'n':len(aa)}
    if not aa: return d
    d['no_candidate']=sum(1 for r in aa if r[arm].get('selected_descriptor') is None)
    d['correct_selected']=sum(1 for r in aa if r[arm].get('selected_correct'))
    d['correct_available']=sum(1 for r in aa if r[arm].get('available_correct'))
    d['correct_available_wrong_selected']=sum(1 for r in aa if r[arm].get('available_correct') and not r[arm].get('selected_correct'))
    d['candidates_no_correct']=sum(1 for r in aa if not r[arm].get('available_correct') and not r[arm].get('audit_unresolved') and r[arm].get('selected_descriptor') is not None)
    d['audit_unresolved']=sum(1 for r in aa if r[arm].get('audit_unresolved'))
    d['errors']=sum(1 for r in rows if arm in r and r[arm].get('status')=='ERROR')
    for h in ('80','1000'):
        ans=sum(r[arm]['metrics'][h]['answered'] for r in aa); wr=sum(r[arm]['metrics'][h]['wrong'] for r in aa); ex=sum(r[arm]['metrics'][h]['exact'] for r in aa)
        d[h]={'answered':ans,'wrong':wr,'exact':ex,'coverage_pct':round(100*ans/(2*int(h)*len(aa)),4) if aa else None,'error_pct_answered':round(100*wr/ans,4) if ans else None}
    d['actions']={'mean':round(sum(r[arm]['actions'] for r in aa)/len(aa),2),'max':max(r[arm]['actions'] for r in aa),'all_leq100':all(r[arm]['actions']<=100 for r in aa)}
    d['cpu_s']={'mean':round(sum(r[arm]['cpu_s'] for r in aa)/len(aa),4),'max':max(r[arm]['cpu_s'] for r in aa),'sum':round(sum(r[arm]['cpu_s'] for r in aa),2)}
    d['timeouts']=sum(1 for r in aa if r[arm].get('status')=='TIMEOUT')
    return d
def paired_selection(rows,base,arm):
    fixes=sum(1 for r in rows if not r[base].get('selected_correct') and r[arm].get('selected_correct'))
    losses=sum(1 for r in rows if r[base].get('selected_correct') and not r[arm].get('selected_correct'))
    gains80=sum(1 for r in rows if not r[base]['metrics']['80']['exact'] and r[arm]['metrics']['80']['exact'])
    loss80=sum(1 for r in rows if r[base]['metrics']['80']['exact'] and not r[arm]['metrics']['80']['exact'])
    gains1k=sum(1 for r in rows if not r[base]['metrics']['1000']['exact'] and r[arm]['metrics']['1000']['exact'])
    loss1k=sum(1 for r in rows if r[base]['metrics']['1000']['exact'] and not r[arm]['metrics']['1000']['exact'])
    return {'selection_fixes':fixes,'selection_losses':losses,'exact80_gains':gains80,'exact80_losses':loss80,'exact1000_gains':gains1k,'exact1000_losses':loss1k}
def by_family(rows):
    out={}
    for f in sorted(set(r['family'] for r in rows)):
        it=[r for r in rows if r['family']==f]
        out[f]={'n':len(it),'arms':{a:arm_stats(it,a) for a in ARMS},
                'C_vs_A':paired_selection(it,'A','C'),'D_vs_A':paired_selection(it,'A','D'),'B_vs_A':paired_selection(it,'A','B')}
    return out
def desc_pred(world,desc):
    if desc is None: return [[],[]]
    if isinstance(desc,list): desc=tuple(desc)
    tapes=worlds.W.tapes(world); mem,step=decode(desc,world['init'][0]); outs=[]
    for t in tapes:
        st=mem; o=[]
        for a in t:
            z=step(st,a)
            if z is None: break
            st,y=z; o.append(y)
        outs.append(o)
    return outs
def matched_primary(seed_worlds,rows):
    wmap={w['id']:w for w in seed_worlds}
    # reconstruct A-D predictions via independently decoded selected descriptors
    preds={}
    truth={}
    for r in rows:
        w=wmap.get(r['id'])
        if w is None: continue
        tapes=worlds.W.tapes(w); truth[r['id']]=[worlds.trace(w,t) for t in tapes]
        preds[r['id']]={}
        for a in ('A','B','C','D'):
            preds[r['id']][a]=desc_pred(w,r[a].get('selected_descriptor'))
    def diff_ci(base,arm,kind,h=80):
        vals=[]; matched_rows=[]
        for r in rows:
            wid=r['id']; w=wmap.get(wid)
            if w is None: continue
            pb=preds[wid][base]; pa=preds[wid][arm]; yy=truth[wid]; tapes=worlds.W.tapes(w)
            if kind=='matched_error':
                mb=ma=mw=0; kk=[]
                for tb,ta,yt in zip(pb,pa,yy):
                    k=min(len(tb),len(ta),h)
                    mb+=sum(1 for i in range(k) if tb[i]!=yt[i]); ma+=sum(1 for i in range(k) if ta[i]!=yt[i]); kk.append(k)
                if sum(kk)>0:
                    d=100.0*(ma-mb)/sum(kk); vals.append(d); matched_rows.append((wid,sum(kk),mb,ma))
                continue
            # exact80 or selection differences are world-level 0/1
            if kind=='exact80':
                eb=all(pb[i][:h]==yy[i][:h] for i in range(len(yy))); ea=all(pa[i][:h]==yy[i][:h] for i in range(len(yy)))
                vals.append(int(ea)-int(eb))
            elif kind=='selection':
                vals.append(int(r[arm]['selected_correct'])-int(r[base]['selected_correct']))
        if not vals: return None
        rng=random.Random(3333); boots=[]
        for _ in range(4000):
            s=0.0
            for _ in range(len(vals)): s+=vals[rng.randrange(len(vals))]
            boots.append(s/len(vals))
        boots.sort()
        out={'worlds':len(vals),'mean_difference':round(sum(vals)/len(vals),4),'ci95':[round(boots[int(.025*len(boots))],4),round(boots[int(.975*len(boots))-1],4)]}
        if kind=='matched_error':
            out['matched_answered']=sum(x[1] for x in matched_rows); out['base_wrong']=sum(x[2] for x in matched_rows); out['arm_wrong']=sum(x[3] for x in matched_rows)
            out['base_error_pct']=round(100*out['base_wrong']/out['matched_answered'],4) if out['matched_answered'] else None
            out['arm_error_pct']=round(100*out['arm_wrong']/out['matched_answered'],4) if out['matched_answered'] else None
            out['note']='Matched-coverage error = errors on shared common-prefix answered steps: first min(len(base),len(arm),80) per tape; paired world bootstrap 4000, seed3333; positive D minus base = worse.'
        return out
    return {'D_vs_A_matched_error_80':diff_ci('A','D','matched_error'),'C_vs_A_matched_error_80':diff_ci('A','C','matched_error'),'B_vs_A_matched_error_80':diff_ci('A','B','matched_error'),'D_vs_A_exact80':diff_ci('A','D','exact80'),'C_vs_A_exact80':diff_ci('A','C','exact80'),'D_vs_A_selection':diff_ci('A','D','selection'),'C_vs_A_selection':diff_ci('A','C','selection')}
def main():
    raw=Path(sys.argv[1]); out=Path(sys.argv[2]) if len(sys.argv)>2 else raw/'analysis.json'
    res={'schema':'phase33_analysis_v1','sets':{}}
    for name in ['historical150','fixed840','fresh_mixed','late_trigger']:
        p=raw/f'{name}.jsonl'
        if not p.exists(): continue
        rows=load(p); S={'n':len(rows),'arms':{a:arm_stats(rows,a) for a in ARMS},'by_family':by_family(rows),'C_vs_A':paired_selection(rows,'A','C'),'D_vs_A':paired_selection(rows,'A','D'),'B_vs_A':paired_selection(rows,'A','B')}
        if name=='fresh_mixed':
            fm=json.loads(Path('reports/phase33-rule-selection/fresh_manifest.json').read_text()); S['fresh_meta']={k:fm[k] for k in ['count','per_seed','family_counts','level_counts','overlap_checked_against','limitation']}
            S['primary_matched']=matched_primary(fm['worlds'],rows)
        res['sets'][name]=S
    out.write_text(json.dumps(res,indent=1,default=str))
    for name,S in res['sets'].items():
        print('==',name,'n',S['n'])
        for a in ARMS:
            d=S['arms'][a]; print(a,'sel',d.get('correct_selected'),'avail',d.get('correct_available'),'wrongsel',d.get('correct_available_wrong_selected'),'nocand',d.get('no_candidate'),'unres',d.get('audit_unresolved'),'ex80',d.get('80',{}).get('exact'),'ex1000',d.get('1000',{}).get('exact'),'cov80',d.get('80',{}).get('coverage_pct'),'err80',d.get('80',{}).get('error_pct_answered'),'ans',d.get('80',{}).get('answered'),'wrong',d.get('80',{}).get('wrong'),'act',d.get('actions',{}).get('max'),'cpu',d.get('cpu_s',{}).get('mean'),'errs',d.get('errors'))
        print(' CvsA',S['C_vs_A']); print(' DvsA',S['D_vs_A']); print(' BvsA',S['B_vs_A'])
        if 'primary_matched' in S: print(' PRIMARY',json.dumps(S['primary_matched'],indent=1))
if __name__=='__main__': main()
