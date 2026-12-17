from __future__ import annotations
import json, random, sqlite3, sys
from pathlib import Path
from collections import Counter, defaultdict
from phase28.bench import worlds
from phase34_fixed.run_fixed import build_manifest, sha
def load(db):
    con=sqlite3.connect(db); meta={k:json.loads(v) for k,v in con.execute('SELECT k,v FROM meta')}
    rows=[json.loads(p) for _,_,p in con.execute('SELECT world_id,arm,payload FROM results')]
    fails=con.execute('SELECT COUNT(*) FROM failures').fetchone()[0]; con.close(); return meta,rows,fails
def summarize(items,arm):
    aa=[r for r in items if r['arm']==arm and r.get('status')!='ERROR']; d={'n':len(aa)}
    d['correct_selected']=sum(r.get('selected_correct',False) for r in aa)
    d['selected_correct_unresolved']=sum(r.get('selected_unresolved',False) for r in aa)
    d['no_candidate']=sum(r.get('selected_descriptor') is None for r in aa)
    d['errors']=sum(1 for r in items if r['arm']==arm and r.get('status')=='ERROR'); d['timeouts']=sum(1 for r in aa if r.get('status')=='TIMEOUT')
    for h in ('80','1000'):
        ans=sum(r['metrics'][h]['answered'] for r in aa); wr=sum(r['metrics'][h]['wrong'] for r in aa); ex=sum(r['metrics'][h]['exact'] for r in aa)
        d[h]={'answered':ans,'wrong':wr,'exact':ex,'coverage_pct':round(100*ans/(2*int(h)*len(aa)),4),'error_pct_answered':round(100*wr/ans,4) if ans else None}
    d['actions']={'mean':round(sum(r['actions'] for r in aa)/len(aa),2),'max':max(r['actions'] for r in aa),'all_leq100':all(r['actions']<=100 for r in aa)}
    d['cpu_s']={'mean':round(sum(r['cpu_s'] for r in aa)/len(aa),4),'max':max(r['cpu_s'] for r in aa),'sum':round(sum(r['cpu_s'] for r in aa),2)}
    if arm=='GATE': d['abstained80']=sum(r.get('abstained80',False) for r in aa)
    return d
def paired(rows,base,arm,h):
    bm={r['world_id']:r for r in rows if r['arm']==base}; am={r['world_id']:r for r in rows if r['arm']==arm}
    vals=[]; gains=losses=0; reg=[]
    for wid in sorted(set(bm)&set(am)):
        b=bm[wid]['metrics'][str(h)]['exact']; a=am[wid]['metrics'][str(h)]['exact']
        vals.append(a-b); gains+=int(not b and a); losses+=int(b and not a)
        if b and not a: reg.append({'world_id':wid,'family':am[wid]['family'],'B32_exact':bool(b),'P34_exact':bool(a),'P34_first_bad':am[wid].get('regression_diag',{}).get('first_bad') if am[wid].get('regression_diag') else None,'correct_candidate_available':am[wid].get('regression_diag',{}).get('correct_candidate_available') if am[wid].get('regression_diag') else None,'available_audit_unresolved':am[wid].get('regression_diag',{}).get('available_audit_unresolved') if am[wid].get('regression_diag') else None})
    rng=random.Random(3434); boots=[]
    for _ in range(4000):
        s=0.0
        for _ in range(len(vals)): s+=vals[rng.randrange(len(vals))]
        boots.append(s/len(vals))
    boots.sort()
    return {'worlds':len(vals),'gains':gains,'losses':losses,'net':gains-losses,'mean_diff':round(sum(vals)/len(vals),4),'ci95':[round(boots[int(.025*len(boots))],4),round(boots[int(.975*len(boots))-1],4)],'regressions':reg}
def main():
    db=sys.argv[1]; out=Path(sys.argv[2]); meta,rows,fails=load(db)
    prim=[r for r in rows if r['arm'] in ('B32','P34')]
    ids=set(meta['manifest']['ids']); pairs={(r['world_id'],r['arm']) for r in prim}
    expected={(w,a) for w in ids for a in ('B32','P34')}
    valid=all(r['manifest_hash']==meta['manifest_hash'] and r['impl_hash']==meta['impl_hash'] and r['config_hash']==meta['config_hash'] for r in rows)
    complete=(pairs==expected and len(prim)==1680)
    res={'schema':'phase34_fixed840_analysis_v1','db':db,'manifest_hash':meta['manifest_hash'],'impl_hash':meta['impl_hash'],'config_hash':meta['config_hash'],
         'selector_matches_6f44642':(meta.get('impl_hashes') if isinstance(meta.get('impl_hashes'),dict) else __import__('phase34_fixed.run_fixed',fromlist=['impl_hashes']).impl_hashes()).get('selector_matches_6f44642'),'phase32_checks':meta['manifest'].get('phase32_checks'),
         'primary_rows':len(prim),'primary_expected':1680,'complete_primary':complete,'all_row_hashes_valid':valid,'failure_records':fails,
         'arms':{a:summarize(rows,a) for a in ('B32','P34','GATE')},
         'P34_vs_B32_80':paired(rows,'B32','P34',80),'P34_vs_B32_1000':paired(rows,'B32','P34',1000)}
    # matched coverage error from stored per-world matched counts
    p34={r['world_id']:r for r in rows if r['arm']=='P34'}
    mm=[r['matched_vs_B32_80'] for r in p34.values()]; k=sum(x['matched_answered'] for x in mm); bw=sum(x['base_wrong'] for x in mm); aw=sum(x['arm_wrong'] for x in mm)
    diffs=[100.0*(x['arm_wrong']-x['base_wrong'])/x['matched_answered'] for x in mm if x['matched_answered']>0]
    rng=random.Random(3434); boots=[]
    for _ in range(4000):
        s=0.0
        for _ in range(len(diffs)): s+=diffs[rng.randrange(len(diffs))]
        boots.append(s/len(diffs))
    boots.sort()
    res['matched_error_P34_vs_B32_80']={'worlds':len(diffs),'matched_answered':k,'base_wrong':bw,'arm_wrong':aw,'base_error_pct':round(100*bw/k,4) if k else None,'arm_error_pct':round(100*aw/k,4) if k else None,'mean_diff_pp':round(sum(diffs)/len(diffs),4),'ci95':[round(boots[int(.025*len(boots))],4),round(boots[int(.975*len(boots))-1],4)],'note':'first min(len(B32),len(P34),80) answered steps per tape; paired world bootstrap4000 seed3434; positive P34-B32 worse'}
    # per family
    byfam={}
    for f in sorted({r['family'] for r in prim}):
        it=[r for r in prim if r['family']==f]; byfam[f]={'n':len({r['world_id'] for r in it}),'arms':{a:summarize(it,a) for a in ('B32','P34')},'paired80':paired(it,'B32','P34',80),'paired1000':paired(it,'B32','P34',1000)}
    res['by_family']=byfam
    res['api_targets']={'definition':'coverage>=85% and error<2% at80','B32':bool(res['arms']['B32']['80']['coverage_pct']>=85 and res['arms']['B32']['80']['error_pct_answered'] is not None and res['arms']['B32']['80']['error_pct_answered']<2),'P34':bool(res['arms']['P34']['80']['coverage_pct']>=85 and res['arms']['P34']['80']['error_pct_answered'] is not None and res['arms']['P34']['80']['error_pct_answered']<2),'GATE':bool(res['arms']['GATE']['80']['coverage_pct']>=85 and res['arms']['GATE']['80']['error_pct_answered'] is not None and res['arms']['GATE']['80']['error_pct_answered']<2)}
    res['primary_valid']=bool(complete and valid)
    out.write_text(json.dumps(res,indent=1,default=str))
    print('complete',complete,'valid',valid,'fails',fails,'meta',res['manifest_hash'],res['impl_hash'])
    for a in ('B32','P34','GATE'):
        d=res['arms'][a]; print(a,{k:d.get(k) for k in ['n','correct_selected','no_candidate','abstained80','errors','timeouts']},'80',d.get('80'),'1000',d.get('1000'),'actions',d.get('actions'),'cpu',d.get('cpu_s'))
    print('paired80',{k:v for k,v in res['P34_vs_B32_80'].items() if k!='regressions'},'regressions',len(res['P34_vs_B32_80']['regressions']))
    print('paired1000',{k:v for k,v in res['P34_vs_B32_1000'].items() if k!='regressions'})
    print('matched',res['matched_error_P34_vs_B32_80']); print('api',res['api_targets'])
if __name__=='__main__': main()
