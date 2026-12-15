from __future__ import annotations
import copy,json,random,sys,time,signal,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from qualification.bench_v2 import V2World, BenchAdapter
from phase17.evidence import EvidenceStore
from phase17.discovery import discover_environment
from phase17.uncertainty import QualifiedSimulator
from phase17.interaction import Outcome, Counters
MAN=json.loads((ROOT/'qualification/benchmark_v2_manifest.json').read_text())
RAW=ROOT/'reports/phase19-root-cause-audit/raw'; RAW.mkdir(parents=True,exist_ok=True)
TRACES=ROOT/'reports/phase19-root-cause-audit/traces'; TRACES.mkdir(parents=True,exist_ok=True)
class TO(BaseException): pass
def alrm(a,b): raise TO()
def specs(kind): return [s for s in MAN['environments'] if s['kind']==kind]
def spec(kind,i=0): return specs(kind)[i]

class ExposedWorld(V2World):
    """Diagnostic oracle: exposes full internal state vector (hidden variables visible)."""
    def observe(self, full):
        return tuple(full)

class HistoryAdapter:
    """Generic interaction adapter with bounded action/observation history features."""
    def __init__(self, world, mode='actions', k=4):
        self.world=world; self.mode=mode; self.k=k; self.counters=Counters()
        self._full=world.initial_full(); self._hist=[]; self._obshist=[]; self._state=self.observe()
        self.labels=list(world.labels()); self.label_ids={l:i for i,l in enumerate(self.labels)}
    def capabilities(self):
        self.counters.metadata_queries+=1
        return {'inspect':True,'observe':True,'execute':True,'reset':True,'snapshot':True,'restore':True}
    def inspect(self):
        self.counters.inspections+=1; return {'actions':self.labels,'capabilities':self.capabilities()}
    def observe(self):
        self.counters.observations+=1; return self._aug()
    def _aug(self):
        base=tuple(self.world.observe(self._full))
        if self.mode=='actions':
            hist=[self.label_ids.get(a,-1) for a in self._hist[-self.k:]]
            while len(hist)<self.k: hist.insert(0,-1)
            return base+tuple(hist)
        elif self.mode=='observations':
            flat=[]
            for obs in self._obshist[-self.k:]:
                flat.extend(list(obs))
            # pad with -1 to fixed length based on initial observation length
            n=len(self.world.observe(self.world.initial_full()))
            while len(flat)<self.k*n: flat=list([-1]*n)+flat
            return base+tuple(flat[:self.k*n])
        return base
    def reset(self):
        self.counters.resets+=1; self.world=V2World(copy.deepcopy(self.world.spec)); self._full=self.world.initial_full(); self._hist=[]; self._obshist=[]; self._state=self._aug(); return self.observe()
    def available_actions(self):
        self.counters.metadata_queries+=1; return self.labels
    def execute(self,action):
        self.counters.actions+=1; before_full=self._full; ns,ok=self.world.step(before_full,action)
        if ok: self._full=tuple(ns)
        obs=tuple(self.world.observe(self._full)); self._hist.append(action); self._obshist.append(obs)
        self._state=self._aug()
        return Outcome(state=self._state,accepted=bool(ok),reward=self.world.reward(self._full),terminated=self.world.terminated(self._full),invariants=self.world.invariants(self._full))
    def snapshot(self):
        self.counters.snapshots+=1; return (copy.deepcopy(self._full),list(self._hist),list(self._obshist))
    def restore(self,snap):
        self.counters.restores+=1; self._full=copy.deepcopy(snap[0]); self._hist=list(snap[1]); self._obshist=list(snap[2]); self._state=self._aug()
    def state(self): return self._aug()

def discover(spec, adapter_kind='base', mode='actions', k=4, budget=250, timeout=12, seed=7000):
    w=V2World(copy.deepcopy(spec))
    if adapter_kind=='base': ad=BenchAdapter(w,'black-box')
    elif adapter_kind=='exposed': ad=BenchAdapter(ExposedWorld(copy.deepcopy(spec)),'black-box')
    elif adapter_kind=='history': ad=HistoryAdapter(w,mode,k)
    elif adapter_kind=='history_exposed': ad=HistoryAdapter(ExposedWorld(copy.deepcopy(spec)),mode,k)
    else: raise ValueError(adapter_kind)
    signal.signal(signal.SIGALRM,alrm); signal.setitimer(signal.ITIMER_REAL,timeout)
    t=time.time()
    try:
        res=discover_environment(ad,spec['id'],seed=seed,action_budget=budget,max_states=160,max_rounds=5,validation_trajectories=2,validation_steps=45)
        signal.setitimer(signal.ITIMER_REAL,0); return res,None,False,time.time()-t,ad
    except TO:
        signal.setitimer(signal.ITIMER_REAL,0); return None,'timeout',True,time.time()-t,ad
    except Exception as e:
        signal.setitimer(signal.ITIMER_REAL,0); return None,f'{type(e).__name__}:{e}',False,time.time()-t,ad

def rows_truth(spec,actions,exposed=False,history_mode=None,k=4):
    w=V2World(copy.deepcopy(spec)); w.params.pop('_draws',None); w.params['_step_n']=0
    full=w.initial_full(); rows=[]; hist=[]; obshist=[]
    for a in actions:
        ns,ok=w.step(full,a); n=ns if ok else full
        obs=tuple(w.observe(n)); hist.append(a); obshist.append(obs)
        base_obs=tuple(n) if exposed else obs
        # build augmented state according to history adapter
        if history_mode=='actions':
            labels=w.labels(); ids={l:i for i,l in enumerate(labels)}
            hh=[ids.get(x,-1) for x in hist[-k:]]
            while len(hh)<k: hh.insert(0,-1)
            obs=base_obs+tuple(hh)
        elif history_mode=='observations':
            nlen=len(obs); flat=[]
            for oo in obshist[-k:]: flat.extend(list(oo))
            while len(flat)<k*nlen: flat=list([-1]*nlen)+flat
            obs=base_obs+tuple(flat[:k*nlen])
        else: obs=base_obs
        rows.append({'action':a,'accepted':bool(ok),'state':list(obs),'visible_state':list(base_obs),'reward':w.reward(n),'terminated':bool(w.terminated(n)),'invariants':list(w.invariants(n))})
        if ok: full=tuple(n)
    return rows

def eval_model_openloop(model,spec,actions,exposed=False,history_mode=None,k=4,qualified=False,store=None):
    rows=rows_truth(spec,actions,exposed=exposed,history_mode=history_mode,k=k)
    w=V2World(copy.deepcopy(spec)); init_full=w.initial_full(); init_obs=tuple(w.observe(init_full))
    start=tuple(init_full) if exposed else init_obs
    if history_mode=='actions': start=start+tuple([-1]*k)
    elif history_mode=='observations':
        nlen=len(init_obs); start=start+tuple([-1]*(k*nlen))
    state=start; matched=0; first=None; emitted=0; wrong=0; acc=0; accm=0; sim=QualifiedSimulator(model,store) if qualified else None
    if getattr(model,'status','UNKNOWN')=='UNKNOWN' or not hasattr(model,'step'):
        return {'requested':len(actions),'matched':0,'complete':False,'accuracy_pct':0,'first_error':{'step':0,'reason':'UNKNOWN'},'coverage_pct':0,'accepted_accuracy_pct':None,'accepted_coverage_pct':0}
    model.compile_python()
    for i,row in enumerate(rows):
        a=row['action']
        if sim is not None:
            p=sim.predict(state,a)
            if p.accepted_by_simulator:
                acc+=1
                # compare visible base portion or full exposed
                exp_full=tuple(row['state'])
                # for history modes, compare visible prefix only plus acceptance; compute base len from visible_state unless exposed
                if history_mode:
                    plen=len(row['visible_state']); exp=tuple(row['visible_state']); pred=tuple(p.state[:plen]) if p.state is not None else None; accbad=(pred!=exp or bool(p.accepted)!=row['accepted'] or p.reward!=row['reward'])
                else:
                    accbad=not (p.state is not None and tuple(p.state)==tuple(row['state']) and bool(p.accepted)==row['accepted'] and p.reward==row['reward'] and bool(p.terminated)==row['terminated'] and list(p.invariants)==row['invariants'])
                if not accbad: accm+=1
            state=p.state if (p.state is not None and p.emitted) else state
        else:
            out=model.step(state,a); emitted+=1
            if history_mode:
                plen=len(row['visible_state']); pred=tuple(out.state[:plen]) if out.state is not None else None; exp=tuple(row['visible_state'])
                bad=(pred!=exp or bool(out.accepted)!=row['accepted'] or out.reward!=row['reward'])
            else:
                bad=not (out.state is not None and tuple(out.state)==tuple(row['state']) and bool(out.accepted)==row['accepted'] and out.reward==row['reward'] and bool(out.terminated)==row['terminated'] and list(out.invariants)==row['invariants'])
            if bad:
                wrong+=1
                if first is None: first={'step':i+1,'action':a,'pred_state':list(out.state) if out.state is not None else None,'true_state':row['state']}
                state=tuple(out.state) if out.state is not None else state
            else: matched+=1; state=tuple(out.state)
    return {'requested':len(actions),'matched':matched,'complete':matched==len(actions),'accuracy_pct':100*matched/len(actions),'first_error':first,
            'emitted':emitted,'wrong':wrong,'qualified_accepted':acc,'qualified_matched':accm,'coverage_pct':100*emitted/len(actions),
            'accepted_coverage_pct':100*acc/len(actions),'accepted_accuracy_pct':100*accm/acc if acc else None}
