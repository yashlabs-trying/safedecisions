from __future__ import annotations
import argparse,json,random,sqlite3,sys
from pathlib import Path
from collections import Counter,defaultdict
from phase28.bench import worlds
from phase36.oracle import decode36
ARMS=('A','D')
def load(db):
    con=sqlite3.connect(db); meta={k:json.loads(v) for k,v in con.execute('select k,v from meta')}; rows=[json.loads(p) for (p,) in con.execute('select payload from results')]; fails=con.execute('select count(*) from failures').fetchone()[0]; con.close(); return meta,rows,fails
def stats(rows,arm):
    aa=[r for r in rows if r['arm']==arm]; d={'n':len(aa)}
    if not aa: return d
    d['selected_correct']=sum(r.get('selected_correct',False) for r in aa); d['selected_unresolved']=sum(r.get('selected_unresolved',False) for r in aa); d['no_candidate']=sum(r.get('selected_descriptor') is None for r in aa)
    d['errors']=sum(r.get('status')=='ERROR' for r in aa); d['timeouts']=sum(r.get('status')=='TIMEOUT' for r in aa)
    for h in ('80','1000'):
        ans=sum(r['metrics'][h]['answered'] for r in aa); wr=sum(r['metrics'][h]['wrong'] for r in aa); ex=sum(r['metrics'][h]['exact'] for r in aa)
        d[h]={'answered':ans,'wrong':wr,'exact':ex,'coverage_pct':round(100*ans/(2*int(h)*len(aa)),4),'error_pct_answered':round(100*wr/ans,4) if ans else None}
    d['actions']={'mean':round(sum(r['actions'] for r in aa)/len(aa),2),'max':max(r['actions'] for r in aa),'all_leq100':all(r['actions']<=100 for r in aa)}
    d['cpu_s']={'mean':round(sum(r['cpu_s'] for r in aa)/len(aa),4),'max':max(r['cpu_s'] for r in aa),'sum':round(sum(r['cpu_s'] for r in aa),2)}
    d['pool_sizes']={'mean':round(sum(r['pool_size'] for r in aa)/len(aa),2),'max':max(r['pool_size'] for r in aa)}
    return d
def paired(rows,h=80):
    am={r['world_id']:r for r in rows if r['arm']=='A'}; dm={r['world_id']:r for r in rows if r['arm']=='D'}
    ex=[]; cov=[]; err=[]; gains=losses=0; regs=[]; new_right=new_wrong=new_ans=0; lost_steps=0; lost_right=lost_wrong=0
    for wid in sorted(set(am)&set(dm)):
        a,d=am[wid],dm[wid]
        ea=a['metrics'][str(h)]['exact']; ed=d['metrics'][str(h)]['exact']; ex.append(ed-ea); gains+=int(not ea and ed); losses+=int(ea and not ed)
        ca=a['metrics'][str(h)]['answered']; cd=d['metrics'][str(h)]['answered']; cov.append(100*(cd-ca)/(2*h))
        # overall error among answered difference proxy using aggregate wrong/answered per world
        erd=(d['metrics'][str(h)]['error_pct_answered'] or 0)-(a['metrics'][str(h)]['error_pct_answered'] or 0); err.append(erd)
        if ea and not ed:
            evs=[]
            for t in d.get('trajectory_first_events',[]):
                for k in ('first_wrong','first_unanswered'):
                    if t.get(k): evs.append((t[k]['step'],k,t[k]))
            regs.append({'world_id':wid,'family':d['family'],'first_event':min(evs)[2] if evs else None,'first_event_kind':min(evs)[1] if evs else None,'A_selected_correct':a.get('selected_correct'),'D_selected_correct':d.get('selected_correct'),'expansion_displaced_correct':bool(a.get('selected_correct') and not d.get('selected_correct'))})
        if cd>ca: new_ans+=cd-ca
        if ca>cd: lost_steps+=ca-cd
    def ci(vals):
        if not vals: return None
        rng=random.Random(3636); boots=[]
        for _ in range(4000):
            s=0.0
            for _ in range(len(vals)): s+=vals[rng.randrange(len(vals))]
            boots.append(s/len(vals))
        boots.sort(); return {'worlds':len(vals),'mean':round(sum(vals)/len(vals),4),'ci95':[round(boots[int(.025*len(boots))],4),round(boots[int(.975*len(boots))-1],4)]}
    return {'exact'+str(h):{'gains':gains,'losses':losses,'net':gains-losses,'paired':ci(ex),'regressions':regs if h==80 else []},'coverage_pp':ci(cov),'error_pp':ci(err)}
def pred_desc(world,desc,h=80):
    if desc is None: return [[],[]]
    if isinstance(desc,list): desc=tuple(desc)
    try: mem,step=decode36(desc,world['init'][0])
    except Exception: return [[],[]]
    tapes=worlds.W.tapes(world); out=[]
    for tape in tapes:
        st=mem; o=[]
        for a in tape[:h]:
            z=step(st,a)
            if z is None: break
            st,y=z
            if not isinstance(y,int) or not (0<=y<2**53): break
            o.append(y)
        out.append(o)
    return out
def detailed(rows,wmap_override=None):
    # reconstruct predictions for A/D selected descriptors to get newly answered right/wrong and matched error
    am={r['world_id']:r for r in rows if r['arm']=='A'}; dm={r['world_id']:r for r in rows if r['arm']=='D'}
    if wmap_override is None:
        wmap={w['id']:w for s in ('fresh','repeat') for w in worlds.suites()[s]}
    else: wmap=wmap_override
    new_ans=new_right=new_wrong=0; lost_steps=0; matched_k=matched_a=matched_d=0; diffs=[]
    for wid in sorted(set(am)&set(dm)):
        w=wmap.get(wid)
        if w is None: continue
        pa=pred_desc(w,am[wid].get('selected_descriptor')); pd=pred_desc(w,dm[wid].get('selected_descriptor')); truth=[worlds.trace(w,t)[:80] for t in worlds.W.tapes(w)]
        for a,d,y in zip(pa,pd,truth):
            la,ld=len(a[:80]),len(d[:80])
            if ld>la:
                for i in range(la,ld): new_ans+=1; new_right+=int(d[i]==y[i]); new_wrong+=int(d[i]!=y[i])
            if la>ld: lost_steps+=la-ld
            k=min(la,ld,80)
            if k:
                mb=sum(1 for i in range(k) if a[i]!=y[i]); md=sum(1 for i in range(k) if d[i]!=y[i])
                matched_k+=k; matched_a+=mb; matched_d+=md; diffs.append(100.0*(md-mb)/k)
    ci=None
    if diffs:
        rng=random.Random(3636); boots=[]
        for _ in range(4000):
            s=0.0
            for _ in range(len(diffs)): s+=diffs[rng.randrange(len(diffs))]
            boots.append(s/len(diffs))
        boots.sort(); ci=[round(boots[int(.025*len(boots))],4),round(boots[int(.975*len(boots))-1],4)]
    return {'newly_answered_steps':new_ans,'newly_answered_right':new_right,'newly_answered_wrong':new_wrong,'newly_answered_error_pct':round(100*new_wrong/new_ans,4) if new_ans else None,
            'lost_answered_steps':lost_steps,'matched_error':{'matched_steps':matched_k,'A_wrong':matched_a,'D_wrong':matched_d,'A_error_pct':round(100*matched_a/matched_k,4) if matched_k else None,'D_error_pct':round(100*matched_d/matched_k,4) if matched_k else None,'mean_diff_pp':round(sum(diffs)/len(diffs),4) if diffs else None,'ci95':ci,'note':'first min(len(A),len(D),80) answered steps per tape; positive D-A worse'}}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--fixed-db'); ap.add_argument('--fresh-db'); ap.add_argument('--transfer-db'); ap.add_argument('--out',type=Path,required=True); args=ap.parse_args()
    out={'schema':'phase36_analysis_v1'}
    target_ids=json.loads(Path('reports/phase36-rule-discovery-expansion/evidence/target152_ids.json').read_text())
    for name,dbp,wmap_override,subset_ids in [('fixed840',args.fixed_db,None,None),('fresh420',args.fresh_db,target_ids if False else None,None),('transfer36',args.transfer_db,None,None)]:
        if not dbp: continue
        meta,rows,fails=load(dbp); S={'meta':meta,'failure_records':fails,'arms':{a:stats(rows,a) for a in ARMS},'paired':{'80':paired(rows,80),'1000':paired(rows,1000)}}
        if name=='fresh420':
            fm=json.loads(Path('reports/phase36-rule-discovery-expansion/raw/fresh/fresh_manifest.json').read_text()); wm={w['id']:w for w in fm['worlds']}; S['fresh_meta']={k:fm[k] for k in ['count','target','family_counts','per_seed','proportions_match','overlap_checked_against','limitation']}; S['detailed']=detailed(rows,wm)
        elif name=='fixed840':
            S['detailed']=detailed(rows,None)
            am={r['world_id']:r for r in rows if r['arm']=='A'}; dm={r['world_id']:r for r in rows if r['arm']=='D'}
            targ=[i for i in target_ids if i in dm]
            S['target152']={'n':len(targ),'A_pool_nonempty':sum(am[i]['pool_size']>0 for i in targ) if False else 0,'D_candidate_produced':sum(dm[i]['pool_size']>0 for i in targ),'D_answered_both_full80':sum(dm[i]['metrics']['80']['answered']==160 for i in targ),'D_exact80':sum(dm[i]['metrics']['80']['exact'] for i in targ),'D_exact1000':sum(dm[i]['metrics']['1000']['exact'] for i in targ),'D_selected_correct':sum(dm[i]['selected_correct'] for i in targ),'A_exact80':sum(am[i]['metrics']['80']['exact'] for i in targ) if targ and targ[0] in am else 0}
            S['previously_solved']={'A_exact80':S['arms']['A']['80']['exact'],'D_exact80':S['arms']['D']['80']['exact'],'regressions':len(S['paired']['80']['exact80']['regressions']),'regression_details':S['paired']['80']['exact80']['regressions'],'displaced_correct':sum(1 for r in S['paired']['80']['exact80']['regressions'] if r['expansion_displaced_correct'])}
            S['decisions']={'exact80_630':S['arms']['D']['80']['exact']>=630,'coverage_85':S['arms']['D']['80']['coverage_pct']>=85,'error_under2':(S['arms']['D']['80']['error_pct_answered'] or 100)<2,'all_three_same_run':bool(S['arms']['D']['80']['exact']>=630 and S['arms']['D']['80']['coverage_pct']>=85 and (S['arms']['D']['80']['error_pct_answered'] or 100)<2)}
        if name=='transfer36':
            tw=json.loads(Path('reports/phase36-rule-discovery-expansion/raw/transfer/transfer_worlds.json').read_text())['worlds']; wm={w['id']:w for w in tw}; S['detailed']=detailed(rows,wm)
        out[name]=S
    args.out.write_text(json.dumps(out,indent=1,default=str))
    for name in ('fixed840','fresh420','transfer36'):
        if name not in out: continue
        S=out[name]; print('==',name)
        for a in ARMS:
            d=S['arms'][a]; print(a,'sel',d.get('selected_correct'),'nocand',d.get('no_candidate'),'ex80',d.get('80',{}).get('exact'),'ex1000',d.get('1000',{}).get('exact'),'ans',d.get('80',{}).get('answered'),'wrong',d.get('80',{}).get('wrong'),'cov',d.get('80',{}).get('coverage_pct'),'err',d.get('80',{}).get('error_pct_answered'),'cpu',d.get('cpu_s',{}).get('mean'),'actmax',d.get('actions',{}).get('max'))
        print(' paired80',{k:v for k,v in S['paired']['80'].items() if k!='regressions'},'regs',len(S['paired']['80']['exact80']['regressions']))
        print(' paired1000',{k:v for k,v in S['paired']['1000'].items() if k!='regressions'})
        if 'detailed' in S: print(' detailed',S['detailed'])
        if name=='fixed840': print(' target152',S['target152']); print(' decisions',S['decisions']); print(' prev',{k:v for k,v in S['previously_solved'].items() if k!='regression_details'})
if __name__=='__main__': main()
