from __future__ import annotations
import copy,json,random,statistics,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'audit'))
from phase19_lib import *
from qualification.bench_v2 import V2World
from phase17.adapters import adapter_from_model,audit_adapter

hidden=[s for s in MAN['environments'] if s['category']=='hidden_latent']
settings=[
 ('baseline_visible','base',None,0),
 ('exposed_full_latent','exposed',None,0),
 ('history_actions_k2','history','actions',2),
 ('history_actions_k4','history','actions',4),
 ('history_actions_k8','history','actions',8),
 ('history_obs_k2','history','observations',2),
 ('history_obs_k4','history','observations',4),
]
recs=[]; t0=time.perf_counter()
for idx,spec in enumerate(hidden):
    rng=random.Random(spec['seed']+910001); labels=spec['params']['labels']; sched=[rng.choice(labels) for _ in range(80)]
    row={'id':spec['id'],'kind':spec['kind'],'settings':{}}
    for name,ak,mode,k in settings:
        res,err,to,wall,ad=discover(spec,adapter_kind=ak,mode=mode or 'actions',k=k,budget=220,timeout=10,seed=9000+idx)
        if res is None:
            row['settings'][name]={'status':'ERROR/TIMEOUT','error':err,'timed_out':to,'success':False,'accuracy_pct':0,'wall_s':wall}; continue
        exposed=(ak=='exposed'); hmode=None if ak in ('base','exposed') else mode; kk=k if hmode else 0
        ev=eval_model_openloop(res.model,spec,sched,exposed=exposed,history_mode=hmode,k=kk,qualified=False)
        hit=sum(1 for r in res.store.records if r.action in labels and r.accepted)+sum(1 for r in res.store.records if r.action in labels)
        row['settings'][name]={'status':getattr(res.model,'status','UNKNOWN'),'success':bool(ev['complete']),'accuracy_pct':ev['accuracy_pct'],
            'first_error':ev.get('first_error'),'actions':res.metrics['total_actions'],'interactions':res.metrics['total_interactions'],'wall_s':wall,
            'evidence_records':len(res.store.records),'unresolved':list(getattr(res.model,'unresolved',[]))[:2],
            'rule_count':res.metrics['rule_count'],'derived':sorted(getattr(res.model,'derived_rules',{}).keys()),
            'rule_json':res.model.to_rule_json() if hasattr(res.model,'to_rule_json') else None}
    recs.append(row); print(idx,spec['id'],spec['kind'],{k:(v.get('success'),round(v.get('accuracy_pct',0),1)) for k,v in row['settings'].items()},flush=True)
out={'n':len(hidden),'settings':[s[0] for s in settings],'records':recs,'wall_seconds':time.perf_counter()-t0,'summary':{}}
for name,_,_,_ in settings:
    rs=[r['settings'][name] for r in recs]; out['summary'][name]={'n':len(rs),'success':sum(1 for r in rs if r.get('success')),'success_pct':100*sum(1 for r in rs if r.get('success'))/len(rs),
        'mean_accuracy_pct':statistics.mean([r.get('accuracy_pct',0) for r in rs]),'mean_actions':statistics.mean([r.get('actions',0) for r in rs]),
        'timeouts':sum(1 for r in rs if r.get('timed_out')),'unknown':sum(1 for r in rs if r.get('status')=='UNKNOWN')}
(RAW/'diag_hidden.json').write_text(json.dumps(out,indent=1,default=str)+'\n')
print(json.dumps(out['summary'],indent=1))
