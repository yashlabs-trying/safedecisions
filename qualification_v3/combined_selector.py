from __future__ import annotations
import copy,json,random,sys,time,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from qualification_v3.bench_v3 import V3World
from qualification_v3.cvc5_v3 import synth_v3
from phase17.interaction import InteractionAdapter
from phase17.discovery import discover_environment
MAN=json.loads((Path(__file__).with_name('benchmark_v3_manifest.json')).read_text()); RAW=ROOT/'reports/phase18/raw'
def truth_rows(spec,actions):
    w=V3World(copy.deepcopy(spec)); w._n=0; st=w.initial(); rows=[]
    for a in actions:
        ns,ok=w.try_step(st,a); after=ns if ok else st
        rows.append({'action':a,'accepted':ok,'state':tuple(after),'reward':w.reward(after)})
        if ok: st=tuple(ns)
    return rows
def eval_phase17(model,spec,actions):
    rows=truth_rows(spec,actions); st=tuple(V3World(copy.deepcopy(spec)).initial()); m=0; acc=0
    if getattr(model,'status','UNKNOWN')=='UNKNOWN': return 0,0
    model.compile_python()
    for r in rows:
        out=model.step(st,r['action'])
        if tuple(out.state)==r['state'] and bool(out.accepted)==r['accepted'] and out.reward==r['reward']: m+=1
        if bool(out.accepted)==r['accepted']: acc+=1
        st=r['state']
    return m,acc
def eval_cvc5(res,spec,actions):
    rows=truth_rows(spec,actions); st=tuple(V3World(copy.deepcopy(spec)).initial()); m=0;acc=0
    for r in rows:
        ps,pok=res['_apply'](r['action'],st); rew=res['_reward'](r['state'])
        if tuple(ps)==r['state'] and bool(pok)==r['accepted'] and rew==r['reward']: m+=1
        if bool(pok)==r['accepted']: acc+=1
        st=r['state']
    return m,acc
def main():
    recs=[]; t0=time.perf_counter()
    for i,spec in enumerate(MAN['environments']):
        if spec['kind'] not in ('poly_counter','token_bucket','role_permissions'): continue
        labels=spec['params']['labels']; rng=random.Random(spec['seed']+551000)
        validation=[rng.choice(labels) for _ in range(80)]
        test=[random.Random(spec['seed']+992000).choice(labels) for _ in range(80)] if False else None
        rng2=random.Random(spec['seed']+992000); test=[rng2.choice(labels) for _ in range(80)]
        t=time.time(); res17=None
        try:
            d=discover_environment(InteractionAdapter(V3World(copy.deepcopy(spec))),spec['id'],seed=18000+i,action_budget=250,max_states=160,max_rounds=5,validation_trajectories=2,validation_steps=45)
            res17=d.model
        except Exception as e: res17=None
        t17=time.time()-t
        t=time.time()
        try: cv=synth_v3(spec,include_mod=True,timeout_ms=300,cegis_rounds=1)
        except Exception as e: cv=None
        tcv=time.time()-t
        v17=eval_phase17(res17,spec,validation) if res17 is not None else (0,0)
        vcv=eval_cvc5(cv,spec,validation) if cv is not None else (0,0)
        choice='phase17' if (v17[0],v17[1]) >= (vcv[0],vcv[1]) else 'cvc5'
        # Evaluate selected on independent test
        if choice=='phase17':
            ev=eval_phase17(res17,spec,test) if res17 is not None else (0,0)
        else:
            ev=eval_cvc5(cv,spec,test) if cv is not None else (0,0)
        recs.append({'id':spec['id'],'kind':spec['kind'],'choice':choice,'validation_phase17':v17,'validation_cvc5':vcv,
                     'test_matched':ev[0],'test_accuracy_pct':100*ev[0]/80,'test_acceptance_matched':ev[1],'success':ev[0]==80,
                     'wall_phase17':t17,'wall_cvc5':tcv})
        print(spec['id'],spec['kind'],'choice',choice,'v17',v17,'vcv5',vcv,'test',ev,flush=True)
    out={'n':len(recs),'success':sum(1 for r in recs if r['success']),'success_pct':100*sum(1 for r in recs if r['success'])/len(recs),
         'by_kind':{},'wall_s':time.perf_counter()-t0,'records':recs}
    for k in sorted({r['kind'] for r in recs}):
        rs=[r for r in recs if r['kind']==k]; out['by_kind'][k]={'n':len(rs),'success':sum(1 for r in rs if r['success']),'mean_acc':statistics.mean([r['test_accuracy_pct'] for r in rs]),'choice_cvc5':sum(1 for r in rs if r['choice']=='cvc5')}
    (RAW/'v3_combined_selector.json').write_text(json.dumps(out,indent=1,default=str)+'\n'); print(json.dumps({k:v for k,v in out.items() if k!='records'},indent=1))
if __name__=='__main__': main()
