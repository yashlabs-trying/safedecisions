from __future__ import annotations
import json,sys,random,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'audit'))
from phase19_lib import *
cases=[('mod_advance',0),('coupled_counters',0),('entity_permissions',0),('sqlite_unique',0),('hidden_counter_effect',0),('threshold_alarm',0)]
recs=[]; t0=time.perf_counter()
for kind,idx in cases:
    sp=specs(kind)[idx]; rng=random.Random(sp['seed']+972000); sched=[rng.choice(sp['params']['labels']) for _ in range(80)]
    for budget,timeout in [(250,15),(600,30),(1000,60)]:
        res,err,to,wall,ad=discover(sp,adapter_kind='base',budget=budget,timeout=timeout,seed=7000)
        if res is None:
            recs.append({'kind':kind,'id':sp['id'],'budget':budget,'timeout':timeout,'status':'ERROR/TIMEOUT','success':False,'error':err,'timed_out':to,'wall':wall}); print(kind,budget,'TIMEOUT/ERR',err,flush=True); continue
        ev=eval_model_openloop(res.model,sp,sched,exposed=False)
        recs.append({'kind':kind,'id':sp['id'],'budget':budget,'timeout':timeout,'status':getattr(res.model,'status','UNKNOWN'),'success':bool(ev['complete']),
                     'accuracy_pct':ev['accuracy_pct'],'first_error':ev.get('first_error'),'actions':res.metrics['total_actions'],'interactions':res.metrics['total_interactions'],
                     'wall':wall,'unresolved':list(getattr(res.model,'unresolved',[]))[:2]})
        print(kind,budget,'success',ev['complete'],'acc',round(ev['accuracy_pct'],1),'actions',res.metrics['total_actions'],'wall',round(wall,2),flush=True)
(RAW/'diag_budget_scaling.json').write_text(json.dumps({'records':recs,'wall_s':time.perf_counter()-t0},indent=1,default=str)+'\n')
