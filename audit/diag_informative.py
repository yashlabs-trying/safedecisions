from __future__ import annotations
import copy,json,random,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'audit'))
from phase19_lib import *
from qualification.bench_v2 import V2World,BenchAdapter
from phase17.evidence import EvidenceStore
from phase17.model import synthesize_world_model,UnknownModel

def collect_store(sp,exposed=False,N=1800,seed=0):
    world=ExposedWorld(copy.deepcopy(sp)) if exposed else V2World(copy.deepcopy(sp))
    store=EvidenceStore(sp['id']); store.set_initial(tuple(world.observe(world.initial_full())))
    rng=random.Random(sp['seed']+seed); labels=world.labels(); acts=0
    while acts<N:
        w=ExposedWorld(copy.deepcopy(sp)) if exposed else V2World(copy.deepcopy(sp)); w.params.pop('_draws',None); w.params['_step_n']=0
        full=w.initial_full(); obs0=tuple(w.observe(full))
        for _ in range(60):
            if acts>=N: break
            a=rng.choice(labels); before=tuple(w.observe(full)); ns,ok=w.step(full,a); n=ns if ok else full; after=tuple(w.observe(n))
            store.add(action=a,before=before,after=after,accepted=bool(ok),reward=w.reward(n),terminated=w.terminated(n),invariants=w.invariants(n),source='diagnostic_exhaustive/informative')
            acts+=1
            if ok: full=tuple(ns)
    return store

def main():
    cases=[('mod_advance',0,False),('coupled_counters',0,False),('entity_permissions',0,False),('sqlite_unique',0,False),('threshold_alarm',0,False),('delayed_visible',0,False),
           ('hidden_counter_effect',0,False),('hidden_counter_effect',0,True),('hidden_gate',0,False),('hidden_gate',0,True),('hidden_resource',0,False),('hidden_resource',0,True),('hidden_mode',0,False),('hidden_mode',0,True),('hidden_delay',0,False),('hidden_delay',0,True)]
    recs=[]; t0=time.perf_counter()
    for kind,idx,exposed in cases:
        sp=specs(kind)[idx]; store=collect_store(sp,exposed=exposed,N=1800,seed=111)
        t=time.time()
        try:
            model=synthesize_world_model(sp['id']+('_exposed' if exposed else ''),tuple(ExposedWorld(copy.deepcopy(sp)).observe(ExposedWorld(copy.deepcopy(sp)).initial_full())) if exposed else tuple(V2World(copy.deepcopy(sp)).observe(V2World(copy.deepcopy(sp)).initial_full())),sp['params']['labels'],store.records,max_depth=4)
            err=None
        except Exception as e:
            model=UnknownModel(sp['id'],f'{type(e).__name__}:{e}'); err=str(e)
        synth_s=time.time()-t
        rng=random.Random(sp['seed']+971000); sched=[rng.choice(sp['params']['labels']) for _ in range(80)]
        ev=eval_model_openloop(model,sp,sched,exposed=exposed,qualified=False)
        rec={'id':sp['id'],'kind':kind,'exposed':exposed,'evidence_records':len(store.records),'status':getattr(model,'status','UNKNOWN'),'unresolved':list(getattr(model,'unresolved',[]))[:3],
             'synth_s':synth_s,'rule_count':len(getattr(model,'actions',{}))+len(getattr(model,'derived_rules',{})),'eval':ev,'error':err,
             'rule_json':model.to_rule_json() if hasattr(model,'to_rule_json') else None}
        recs.append(rec); print(kind,'exposed' if exposed else 'visible','status',rec['status'],'acc',round(ev['accuracy_pct'],1),'complete',ev['complete'],'unres',rec['unresolved'][:1],flush=True)
    (RAW/'diag_informative_observations.json').write_text(json.dumps({'records':recs,'wall_s':time.perf_counter()-t0},indent=1,default=str)+'\n')
if __name__=='__main__': main()
