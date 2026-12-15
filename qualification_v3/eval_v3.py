from __future__ import annotations
import copy,json,random,signal,sys,time,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from qualification_v3.bench_v3 import V3World
from phase17.interaction import InteractionAdapter
from phase17.discovery import discover_environment
from phase17.uncertainty import QualifiedSimulator
MAN=json.loads((Path(__file__).with_name('benchmark_v3_manifest.json')).read_text())
RAW=Path('reports/phase18/raw'); RAW.mkdir(parents=True,exist_ok=True)
class TO(BaseException): pass
def alrm(a,b): raise TO()
def truth(spec,actions):
    w=V3World(copy.deepcopy(spec)); w._n=0; st=w.initial(); rows=[]
    for a in actions:
        ns,ok=w.try_step(st,a); n=ns if ok else st
        rows.append({'action':a,'accepted':ok,'state':list(n),'reward':w.reward(n),'terminated':w.terminated(n),'invariants':list(w.invariants(n))})
        if ok: st=tuple(n)
    return rows
def compare(pred,row,accepted,reward,term,inv):
    return not (tuple(pred)==tuple(row['state']) and bool(accepted)==bool(row['accepted']) and reward==row['reward'] and bool(term)==bool(row['terminated']) and list(inv)==row['invariants'])
def discover(spec,timeout=20,budget=250,seed=0):
    signal.signal(signal.SIGALRM,alrm); signal.setitimer(signal.ITIMER_REAL,timeout)
    try:
        res=discover_environment(InteractionAdapter(V3World(copy.deepcopy(spec))),spec['id'],seed=seed,action_budget=budget,max_states=160,max_rounds=5,validation_trajectories=2,validation_steps=45)
        signal.setitimer(signal.ITIMER_REAL,0); return res,None,False
    except TO:
        signal.setitimer(signal.ITIMER_REAL,0); return None,'timeout',True
    except Exception as e:
        signal.setitimer(signal.ITIMER_REAL,0); return None,f'{type(e).__name__}:{e}',False
def eval_model(model,store,spec,actions):
    rows=truth(spec,actions); state=tuple(V3World(copy.deepcopy(spec)).initial()); matched=0; first=None; qacc=0; qmatch=0
    sim=QualifiedSimulator(model,store) if not hasattr(model,'unresolved') or getattr(model,'status','')!='UNKNOWN' else None
    for i,row in enumerate(rows):
        if getattr(model,'status','UNKNOWN')=='UNKNOWN':
            bad=True
        else:
            out=model.step(state,row['action']); bad=compare(out.state,row,out.accepted,out.reward,out.terminated,out.invariants)
        if not bad: matched+=1
        elif first is None: first={'step':i+1,'action':row['action']}
        if sim is not None:
            p=sim.predict(state,row['action'])
            if p.accepted_by_simulator:
                qacc+=1
                if not compare(p.state,row,p.accepted,p.reward,p.terminated,p.invariants): qmatch+=1
        state=tuple(row['state'])
    return {'requested':len(actions),'matched':matched,'accuracy_pct':100*matched/len(actions),'complete':matched==len(actions),'first_error':first,
            'qualified_accepted':qacc,'qualified_matched':qmatch,'qualified_coverage_pct':100*qacc/len(actions),'qualified_accuracy_pct':100*qmatch/qacc if qacc else None}
def run(seedbase=18000):
    recs=[]; t0=time.perf_counter()
    for i,spec in enumerate(MAN['environments']):
        rng=random.Random(spec['seed']+991000); sched=[rng.choice(spec['params']['labels']) for _ in range(80)]
        res,err,to=discover(spec,seed=seedbase+i)
        if res is None:
            recs.append({'id':spec['id'],'kind':spec['kind'],'success':False,'status':'ERROR/TIMEOUT','error':err,'timed_out':to}); continue
        ev=eval_model(res.model,res.store,spec,sched)
        recs.append({'id':spec['id'],'kind':spec['kind'],'status':getattr(res.model,'status','UNKNOWN'),'success':bool(ev['complete']),'eval':ev,
                     'actions':res.metrics['total_actions'],'interactions':res.metrics['total_interactions'],'wall':res.metrics['wall_seconds'],
                     'unresolved':getattr(res.model,'unresolved',[]),'rule_json':res.model.to_rule_json() if hasattr(res.model,'to_rule_json') else None})
        if i%6==0: print('v3',i,spec['id'],spec['kind'],ev['complete'],flush=True)
    by={}
    for kind in sorted({r['kind'] for r in recs}):
        rs=[r for r in recs if r['kind']==kind]; by[kind]={'n':len(rs),'success':sum(1 for r in rs if r['success']),'success_pct':100*sum(1 for r in rs if r['success'])/len(rs),
             'mean_accuracy_pct':statistics.mean([r.get('eval',{}).get('accuracy_pct',0) for r in rs]),'timeouts':sum(1 for r in rs if r.get('timed_out'))}
    out={'manifest_sha256':__import__('hashlib').sha256((Path(__file__).with_name('benchmark_v3_manifest.json')).read_bytes()).hexdigest(),
         'n':len(recs),'success':sum(1 for r in recs if r['success']),'success_pct':100*sum(1 for r in recs if r['success'])/len(recs),'by_kind':by,'wall_s':time.perf_counter()-t0,'records':recs}
    (RAW/'v3_baseline.json').write_text(json.dumps(out,indent=1,default=str)+'\n'); print(json.dumps({k:v for k,v in out.items() if k!='records'},indent=1))
if __name__=='__main__': run()
