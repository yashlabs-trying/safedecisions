"""Stitch worker: two-memory architecture, curriculum, caching vs Stitch abstractions."""
from __future__ import annotations
import copy, json, subprocess, time, statistics, sys, os, pickle, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from phase17.interaction import GenericEnvironment, InteractionAdapter, Outcome
from phase17.discovery import discover_environment
from phase17.adapters import adapter_from_model, audit_adapter
from phase17.uncertainty import QualifiedSimulator
from phase17.model import UnknownModel
from qualification.evaluate_v2 import truth_trajectory, random_schedule, evaluate_model
RAW=ROOT/'research/stitch/raw'; RAW.mkdir(parents=True,exist_ok=True)
STITCH=ROOT/'research/stitch/upstream/target/release/compress'

class CurrEnv(GenericEnvironment):
    def __init__(self, family, seed, params=None):
        self.family=family; self.seed=seed; self.params=params or {}; self.cap=params.get('cap',seed%4+3) if params else seed%4+3
        self.kind=family; self._n=0
    def initial(self):
        if self.family=='counter': return (self.seed%3,)
        if self.family=='toggle': return (0,0)
        if self.family=='resource': return (0, self.seed%2, self.cap)
        if self.family=='permission': return (1,0,0,0)
        if self.family=='threshold': return (0,0,self.seed%3)
        if self.family=='mixed': return (0,0,0,0)
        if self.family=='misleading': return (0,0)
        if self.family=='changed': return (self.seed%3,)
        return (0,)
    def labels(self):
        return {'counter':['inc','dec','reset'],'toggle':['flip','set1','set0'],'resource':['collect','spend','toggle'],'permission':['write','ro','rw','delete'],'threshold':['pump','drain','vent'],'mixed':['a','b','c','d'],'misleading':['flip','set1','set0'],'changed':['inc','dec','reset']}[self.family]
    def try_step(self,s,a):
        if self.family=='counter':
            x=s[0]
            if a=='inc': x=min(self.cap,x+1)
            elif a=='dec':
                if x<=0: return s,False
                x-=1
            elif a=='reset':
                if x==0: return s,False
                x=0
            else: return s,False
            return (x,),True
        if self.family in ('toggle','misleading'):
            on,mode=s
            if a in ('flip','set1','set0'):
                if self.family=='misleading':
                    # same interface/length as toggle but toggle sets mode and no state change; intentionally different
                    if a=='flip': mode=1-mode
                    elif a=='set1': on=1; mode=1
                    else: on=0; mode=0
                else:
                    if a=='flip': on=1-on
                    elif a=='set1': on=1
                    else: on=0
            else: return s,False
            return (on,mode),True
        if self.family=='resource':
            res,en,cap=s
            if a=='collect': res=min(cap,res+1)
            elif a=='spend':
                if res<=0: return s,False
                res-=1
            elif a=='toggle': en=1-en
            else: return s,False
            return (res,en,cap),True
        if self.family=='permission':
            ex,wr,ro,siz=s
            if a=='write':
                if not ex: return (1,1,0,min(4,siz+1)),True
                if ro: return s,False
                return (1,1,0,min(4,siz+1)),True
            if a=='ro':
                if not ex: return s,False
                return (1,1,1,siz),True
            if a=='rw':
                if not ex: return s,False
                return (1,1,0,siz),True
            if a=='delete':
                if not ex: return s,False
                return (0,0,0,0),True
            return s,False
        if self.family=='threshold':
            level,p,alarm=s
            if a=='pump': level=min(4,level+1); p=min(4,p+1)
            elif a=='drain':
                if level<=0: return s,False
                level-=1
            elif a=='vent':
                if p<2: return s,False
                p=0; level=max(0,level-1)
            else: return s,False
            return (level,p,int(p>=2)),True
        if self.family=='mixed':
            x,y,z,w=s
            if a=='a': x=min(3,x+1); y=x%2
            elif a=='b':
                if y==0: return s,False
                y-=1; z=min(3,z+1)
            elif a=='c': w=1-w
            elif a=='d':
                if x<=0 or z<=0: return s,False
                x-=1; z-=1
            else: return s,False
            return (x,y,z,w),True
        if self.family=='changed':
            x=s[0]
            self._n+=1
            if a=='inc':
                x=min(self.cap, x + (2 if self._n>4 else 1))
            elif a=='dec':
                if x<=0: return s,False
                x-=1
            elif a=='reset':
                if x==0: return s,False
                x=0
            else: return s,False
            return (x,),True
        return s,False
    def reward(self,s):
        if self.family in ('counter','changed'): return float(s[0])
        if self.family=='toggle': return float(s[0])
        if self.family=='resource': return float(s[0])
        if self.family=='permission': return float(s[3])
        if self.family=='threshold': return float(s[0])
        if self.family=='mixed': return float(s[0]+s[2])
        if self.family=='misleading': return float(s[0])
        return 0.0
    def terminated(self,s): return False
    def invariants(self,s): return (True,)

class MemoryStore:
    def __init__(self,path):
        self.path=Path(path); self.records={}
        if self.path.exists(): self.records=json.loads(self.path.read_text())
    def save(self): self.path.write_text(json.dumps(self.records,indent=1,default=str)+'\n')
    def key(self, env):
        return f"{tuple(env.labels())}|obs={len(env.initial())}"
    def exact_key(self, env):
        return self.key(env)+f"|init={tuple(env.initial())}|cap={getattr(env,'cap',None)}"
    def put(self, env, model):
        rule=model.to_rule_json(); schema_key=self.key(env); ex_key=self.exact_key(env)
        h=hashlib.sha256(ex_key.encode()).hexdigest()[:16]
        mpath=self.path.parent/(self.path.stem+f'_model_{h}.pkl')
        pm=copy.deepcopy(model)
        for attr in ('_compiled_state_effects','_compiled_pre','_compiled_derived','_compiled_reward','_compiled_term','_compiled_invariants'):
            if hasattr(pm,attr): setattr(pm, attr, {} if attr in ('_compiled_state_effects','_compiled_pre','_compiled_derived') else (None if attr in ('_compiled_reward','_compiled_term') else []))
        with open(mpath,'wb') as f: pickle.dump(pm,f)
        rec={'schema_key':schema_key,'exact_key':ex_key,'rule':rule,'model_path':str(mpath),'evidence_count':len(rule.get('evidence',[])),'validated':True,'uses':0,'invalidations':0}
        self.records[ex_key]=rec; self.save()
    def get_model(self, rec):
        if rec.get('model_path') and Path(rec['model_path']).exists():
            with open(rec['model_path'],'rb') as f: mm=pickle.load(f)
            mm.compile_python(); return mm
        return MODEL_CACHE.get(rec['exact_key'])
    def candidates(self, env):
        k=self.key(env); return [r for r in self.records.values() if r.get('schema_key')==k]

def eval_truth(env, actions):
    w=copy.deepcopy(env); w._n=0; full=w.initial(); rows=[]
    for a in actions:
        ns,ok=w.try_step(full,a); newfull=ns if ok else full
        rows.append({'action':a,'accepted':ok,'state':list(newfull),'reward':w.reward(newfull),'terminated':w.terminated(newfull),'invariants':list(w.invariants(newfull))})
        if ok: full=tuple(newfull)
    return rows

def strict_eval(model, env, sched):
    rows=eval_truth(env,sched)
    if isinstance(model,UnknownModel) or getattr(model,'status','UNKNOWN')=='UNKNOWN': return {'matched':0,'requested':len(sched),'complete':False}
    model.compile_python(); state=tuple(env.initial()); matched=0; first=None
    for i,row in enumerate(rows):
        out=model.step(state,row['action'])
        bad=(tuple(out.state)!=tuple(row['state'])) or (bool(out.accepted)!=row['accepted']) or (out.reward!=row['reward'])
        if not bad: matched+=1
        elif first is None: first={'step':i+1,'action':row['action']}
        state=tuple(row['state'])
    return {'matched':matched,'requested':len(sched),'complete':matched==len(sched),'first_error':first}

# Build 60-env curriculum: 6 mechanism families * 8 variants + 12 changed/misleading
curriculum=[]
for fam in ('counter','toggle','resource','permission','threshold','mixed'):
    for j in range(8):
        curriculum.append((f'{fam}_{j}', fam, j+1, {}))
for j in range(6):
    curriculum.append((f'misleading_{j}','misleading',j+1,{}))
    curriculum.append((f'changed_{j}','changed',j+1,{}))

def run_variant(variant):
    records=[]; mem=MemoryStore(RAW/f'memory_{variant}.json')
    if mem.path.exists() and variant!='persistent_load': mem.path.unlink(); mem.records={}
    if variant=='persistent_load':
        if not mem.path.exists(): pass
    # persistent_load expects a previously built file from exact/param run; we copy outside in driver
    t0=time.perf_counter()
    for idx,(name,fam,seed,params) in enumerate(curriculum):
        env=CurrEnv(fam,seed,params)
        sched=random_schedule({'id':name,'category':'cur','kind':fam,'seed':seed,'params':{'labels':env.labels(),'initial_full':list(env.initial())}},80,seed+555000) if False else None
        # generate schedule directly labels
        import random
        rng=random.Random(seed+555000); sched=[rng.choice(env.labels()) for _ in range(80)]
        t_start=time.time(); source='cold'; candidate=None; validation_actions=0; reuse_rejected=0; discovery_actions=0; discovery_interactions=0
        if variant in ('exact','param','stitch','stitch_validated','persistent_load'):
            # exact cache: match exact key; param: any schema candidate; stitch: same as param + abstraction store (same structural lookup)
            cands=[]
            if variant=='exact':
                rec=mem.records.get(mem.exact_key(env)); cands=[rec] if rec else []
            else:
                cands=mem.candidates(env)
            # validate candidate against fresh adapter/environment (adversarial probes)
            for rec in cands:
                # reconstruct model from stored rule JSON? We didn't persist model; store model path? Instead keep in-memory model cache globally.
                model=mem.get_model(rec)
                if model is None: continue
                m2=copy.deepcopy(model); m2.initial=tuple(env.initial()); m2.compile_python()
                # quick adversarial audit using phase17 Audit on current env
                audit=audit_adapter(adapter_from_model(m2,name='mem'), env, strategy='hybrid', budget=25, seed=seed)
                validation_actions+=audit['probes']
                if not audit['detected']:
                    candidate=m2; source=variant; break
                else:
                    reuse_rejected+=1
        if candidate is not None:
            model=candidate
        else:
            res=discover_environment(InteractionAdapter(env),name,seed=seed,action_budget=120,max_states=100,max_rounds=4,validation_trajectories=2,validation_steps=30)
            model=res.model; discovery_actions=res.metrics['total_actions']; discovery_interactions=res.metrics['total_interactions']
            # validate and promote to permanent memory
            if isinstance(model,UnknownModel) or getattr(model,'status','')=='UNKNOWN':
                audit={'detected':True,'probes':0}
            else:
                audit=audit_adapter(adapter_from_model(model,name='new'), env, strategy='hybrid', budget=25, seed=seed)
            validation_actions+=audit['probes']
            if audit and not audit.get('detected',False) and not isinstance(model,UnknownModel) and getattr(model,'status','')!='UNKNOWN':
                MODEL_CACHE[mem.exact_key(env)]=model
                mem.put(env,model)
        ev=strict_eval(model,env,sched)
        wall=time.time()-t_start
        records.append({'id':name,'family':fam,'variant':variant,'source':source,'validation_actions':validation_actions,'discovery_actions':discovery_actions,'discovery_interactions':discovery_interactions,
                        'reuse_rejected':reuse_rejected,'wall_s':wall,'complete':ev['complete'],'matched':ev['matched'],
                        'requested':ev['requested'],'accuracy_pct':100*ev['matched']/ev['requested'],
                        'memory_entries':len(mem.records),'rule_bytes':len(json.dumps(model.to_rule_json())) if hasattr(model,'to_rule_json') else None})
    return {'variant':variant,'records':records,'wall_s':time.perf_counter()-t0,'mean_wall':statistics.mean(r['wall_s'] for r in records),
            'mean_validation_actions':statistics.mean(r['validation_actions'] for r in records),
            'reuse_count':sum(1 for r in records if r['source']!='cold'),'complete':sum(1 for r in records if r['complete']),
            'memory_entries_final':max(r['memory_entries'] for r in records)}

MODEL_CACHE={}
def main():
    results=[]
    # cold / exact / param in-process
    for v in ('cold','exact','param'):
        MODEL_CACHE.clear()
        if v!='cold':
            # build memory fresh in same run; ensure cold models discovered as needed
            pass
        r=run_variant(v); results.append(r)
        print(v,'wall',round(r['wall_s'],2),'reuse',r['reuse_count'],'complete',r['complete'],'valact',round(r['mean_validation_actions'],1),flush=True)
    # persistence across process: save memory from param run exists? run_variant('param') wrote memory_param.json; copy to memory_persistent_load.json then new process load
    src=RAW/'memory_param.json'; dst=RAW/'memory_persistent_load.json'
    if src.exists(): dst.write_text(src.read_text())
    # write intermediate summary for driver to invoke persistent in new process
    (RAW/'inprocess_summary.json').write_text(json.dumps(results,indent=1)+'\n')
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='persistent':
        MODEL_CACHE.clear(); r=run_variant('persistent_load'); (RAW/'persistent_result.json').write_text(json.dumps(r,indent=1,default=str)+'\n'); print('persistent complete',r['complete'],'reuse',r['reuse_count'],flush=True)
    else: main()
