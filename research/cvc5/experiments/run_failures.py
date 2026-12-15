import copy, json, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'research/cvc5/experiments'))
from sygus_pipeline import synth_env, MAN
RAW=ROOT/'research/cvc5/raw'; RAW.mkdir(parents=True,exist_ok=True)
KINDS=['mod_advance','coupled_counters','entity_permissions','sqlite_unique']
variants=[('base_no_mod',False,0),('expanded_no_cegis',True,0),('expanded_cegis',True,2)]
records=[]; t0=time.perf_counter()
for kind in KINDS:
    specs=[s for s in MAN['environments'] if s['kind']==kind]
    for variant,mod,cegis in variants:
        for spec in specs:
            t=time.time()
            try:
                r=synth_env(spec,include_mod=mod,timeout_ms=300,max_actions=None,cegis_rounds=cegis)
                r['variant']=variant; r['wall_seconds']=time.time()-t
                records.append(r)
                print(kind,variant,spec['id'],'resolved',r['resolved'],'acc',r['heldout']['accuracy_pct'],'t',round(r['wall_seconds'],2),flush=True)
            except Exception as e:
                records.append({'id':spec['id'],'kind':kind,'variant':variant,'error':f'{type(e).__name__}:{e}','resolved':False,'wall_seconds':time.time()-t})
                print('ERR',kind,variant,spec['id'],type(e).__name__,e,flush=True)
summary={'variants':[v[0] for v in variants],'kinds':KINDS,'records':records,'by_kind_variant':{},'wall_seconds':time.perf_counter()-t0}
for kind in KINDS:
    summary['by_kind_variant'][kind]={}
    for variant,_,_ in variants:
        rs=[r for r in records if r.get('kind')==kind and r.get('variant')==variant]
        summary['by_kind_variant'][kind][variant]={
            'n':len(rs),'resolved':sum(1 for r in rs if r.get('resolved')),
            'resolved_pct':100.0*sum(1 for r in rs if r.get('resolved'))/max(1,len(rs)),
            'mean_accuracy_pct':sum((r.get('heldout') or {}).get('accuracy_pct',0) for r in rs)/max(1,len(rs)),
            'mean_wall_s':sum(r.get('wall_seconds',0) for r in rs)/max(1,len(rs)),
            'timeouts':sum((r.get('stats') or {}).get('timeouts',0) for r in rs),
            'unsat':sum((r.get('stats') or {}).get('unsat',0) for r in rs),
            'cegis_examples':sum((r.get('stats') or {}).get('cegis_examples_added',0) for r in rs),
        }
(RAW/'failures_synthesis.json').write_text(json.dumps(summary,indent=1,default=str)+'\n')
print(json.dumps(summary['by_kind_variant'],indent=1))
