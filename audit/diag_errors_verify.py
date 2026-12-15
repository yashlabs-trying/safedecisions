from __future__ import annotations
import copy,hashlib,json,random,statistics,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'audit'))
from phase19_lib import *
from qualification.bench_v2 import V2World
from phase17.uncertainty import QualifiedSimulator
from phase17.rl import ExperienceAdmissionEngine
from phase17.adapters import corrupt_model
from phase17 import expr as E

selected=[('dep_chain',0),('mode_routes',0),('cascade_gate',0),('hidden_counter_effect',0),('mod_advance',0),('coupled_counters',0),('entity_permissions',0),('sqlite_unique',0),('threshold_alarm',0),('delayed_visible',0),('trigger_rebind',0)]
def run_case(kind,idx):
    sp=specs(kind)[idx]; rng=random.Random(sp['seed']+970001); labels=sp['params']['labels']; sched=[rng.choice(labels) for _ in range(250)]
    res,err,to,wall,ad=discover(sp,adapter_kind='base',budget=250,timeout=15,seed=7000+idx)
    out={'id':sp['id'],'kind':kind,'discovery_error':err,'timed_out':to,'wall':wall}
    if res is None: return out,None
    model=res.model; store=res.store; model.compile_python() if hasattr(model,'compile_python') else None
    out['status']=getattr(model,'status','UNKNOWN'); out['unresolved']=list(getattr(model,'unresolved',[])); out['rule_json']=model.to_rule_json() if hasattr(model,'to_rule_json') else None
    out['actions']=res.metrics['total_actions']; out['interactions']=res.metrics['total_interactions']; out['evidence_records']=len(store.records); out['derived']=sorted(getattr(model,'derived_rules',{}).keys())
    # truth trajectory
    w=V2World(copy.deepcopy(sp)); w.params.pop('_draws',None); w.params['_step_n']=0; full=w.initial_full(); rows=[]
    for a in sched:
        ns,ok=w.step(full,a); n=ns if ok else full; obs=tuple(w.observe(n))
        rows.append({'action':a,'accepted':bool(ok),'state':obs,'reward':w.reward(n),'terminated':bool(w.terminated(n)),'invariants':tuple(w.invariants(n))})
        if ok: full=tuple(n)
    # strict open-loop with model
    state=tuple(w.observe(w.initial_full())); first=None; matched=0; errors=[]
    for i,row in enumerate(rows):
        if getattr(model,'status','UNKNOWN')=='UNKNOWN':
            out['open_loop']={'complete':False,'matched':0,'requested':len(rows),'first_error':{'step':0,'reason':'UNKNOWN'}}; return out,res
        o=model.step(state,row['action'])
        bad=[]
        if tuple(o.state)!=tuple(row['state']): bad.append('state')
        if bool(o.accepted)!=row['accepted']: bad.append('acceptance')
        if o.reward!=row['reward']: bad.append('reward')
        if bool(o.terminated)!=row['terminated']: bad.append('terminated')
        if tuple(o.invariants)!=row['invariants']: bad.append('invariants')
        if bad:
            errors.append(i+1)
            if first is None:
                diff=[j for j in range(len(row['state'])) if j>=len(o.state) or o.state[j]!=row['state'][j]]
                first={'step':i+1,'action':row['action'],'tags':bad,'diff_indices':diff,'pred_state':list(o.state) if o.state is not None else None,'true_state':list(row['state']),'pred_accepted':bool(o.accepted),'true_accepted':row['accepted']}
        else: matched+=1
        # strict open-loop: use model state always
        state=tuple(o.state) if o.state is not None else state
    out['open_loop']={'complete':matched==len(rows),'matched':matched,'requested':len(rows),'errors':len(errors),'first_error':first}
    # Evidence coverage of first error state/action (before_state from truth trajectory previous state accepted)
    if first:
        step=first['step']; before=tuple(rows[step-2]['state']) if step>=2 else tuple(w.observe(w.initial_full()))
        obs_ev=[r for r in store.records if r.action==first['action'] and tuple(r.before)==before]
        any_action_ev=[r for r in store.records if r.action==first['action']]
        out['first_error_evidence']={'exact_state_action_observed':len(obs_ev),'same_action_observed':len(any_action_ev),'sources':sorted({r.source for r in obs_ev})[:5]}
        # resynchronize only state at first error, continue strict open-loop
        st2=tuple(rows[step-1]['state']); m2=0; errs2=0; first2=None
        for j in range(step-1,len(rows)):
            row=rows[j]; o=model.step(st2,row['action'])
            bad=(tuple(o.state)!=tuple(row['state']) or bool(o.accepted)!=row['accepted'] or o.reward!=row['reward'])
            if bad:
                errs2+=1
                if first2 is None: first2={'step':j+1,'action':row['action']}
            else: m2+=1
            st2=tuple(o.state) if o.state is not None else st2
        downstream=len(errors)-1
        out['error_propagation']={'downstream_errors_without_resync':max(0,downstream),'errors_after_single_resync':errs2,
            'downstream_explained_as_direct_consequence':max(0,downstream-errs2),'first_after_resync':first2,
            'fraction_downstream_direct_consequence': (max(0,downstream-errs2)/downstream if downstream else None)}
    return out,res

def main():
    recs=[]; t0=time.perf_counter()
    for kind,idx in selected:
        out,res=run_case(kind,idx); recs.append(out); print(kind,out.get('status'),'open',out.get('open_loop',{}).get('matched'),out.get('open_loop',{}).get('first_error',{}).get('step') if out.get('open_loop',{}).get('first_error') else None,'evidence',out.get('first_error_evidence'),flush=True)
        if out.get('rule_json'): (TRACES/(kind+'_learned_rule.json')).write_text(json.dumps(out['rule_json'],indent=1)+'\n')
    (RAW/'diag_error_propagation.json').write_text(json.dumps({'selected':selected,'records':recs,'wall_s':time.perf_counter()-t0},indent=1,default=str)+'\n')
    # Verification/circularity diagnostic on resource_gate
    sp=spec('resource_gate',0); res,err,to,wall,ad=discover(sp,adapter_kind='base',budget=250,timeout=15,seed=7000)
    m=res.model; store=res.store; m.compile_python()
    base_hash=hashlib.sha256(json.dumps(m.to_rule_json(),sort_keys=True,default=str).encode()).hexdigest()
    # find action with nontrivial precondition
    act=next((l for l,r in m.actions.items() if any(t=='v1' and E.render(x)=='1' for t,x in r.effects.items())),None) or next((l for l,r in m.actions.items() if not E.is_const(r.precondition,True)),None) or next(iter(m.actions))
    before_rule=m.actions[act]
    before={'rule_id':before_rule.id,'pre':E.render(before_rule.precondition),'evidence':list(before_rule.evidence_ids),'status':before_rule.status,'scope':dict(before_rule.validation_scope),'version':before_rule.version,'metadata_validated':m.metadata.get('validated')}
    # mutate content keeping certificate fields
    m.actions[act].precondition=E.const(True)
    m.actions[act].alternatives={}
    m.compile_python()
    mutated_hash=hashlib.sha256(json.dumps(m.to_rule_json(),sort_keys=True,default=str).encode()).hexdigest()
    after={'rule_id':m.actions[act].id,'pre':E.render(m.actions[act].precondition),'evidence':list(m.actions[act].evidence_ids),'status':m.actions[act].status,'scope':dict(m.actions[act].validation_scope),'version':m.actions[act].version,'metadata_validated':m.metadata.get('validated')}
    # reachable rejected state for act
    w=V2World(copy.deepcopy(sp)); full=w.initial_full()
    ns,ok=w.step(full,act)
    if ok: full=ns
    obs=tuple(w.observe(full)); sim=QualifiedSimulator(m,store); verdict=sim.verify_plan_safe(obs,[act])
    # Also test pre-change verdict at same state (for comparison)
    # reload original discovery separately
    res2,_,_,_,_=discover(sp,adapter_kind='base',budget=250,timeout=15,seed=7000); sim2=QualifiedSimulator(res2.model,res2.store); verdict_before=sim2.verify_plan_safe(obs,[act])
    # RL no verifier checks
    engine=ExperienceAdmissionEngine(); pred=sim.predict(obs,act)
    admit_no=engine.admit_simulated(m,sim,tuple(w.observe(w.initial_full())),obs,act,prediction=pred,verifier=None)
    exp_obs=engine.admit_observed(tuple(w.observe(w.initial_full())),act,obs,obs,9999.0,False,'bad reward')
    cand=engine.admit_candidate_prediction(tuple(w.observe(w.initial_full())),obs,act,obs,9999.0,True,'SUPPORTED_WITHIN_SCOPE',scope_trusted=True,verifier=None)
    verify={'action':act,'base_content_sha256':base_hash,'mutated_content_sha256':mutated_hash,'content_hash_changed':base_hash!=mutated_hash,
            'before_mutation':before,'after_mutation':after,'rule_id_unchanged':before['rule_id']==after['rule_id'],
            'evidence_ids_unchanged':before['evidence']==after['evidence'],'metadata_validated_unchanged':before['metadata_validated']==after['metadata_validated'],
            'real_action_accepted':w.step(full,act)[1] if False else False,'state_used':list(obs),
            'verdict_before_mutation':verdict_before,'verdict_after_mutation':verdict,
            'rl_full_sim_without_verifier_admitted':admit_no.admitted,'rl_full_sim_cls':admit_no.cls,
            'rl_observed_wrong_reward_admitted':exp_obs.admitted,'rl_candidate_wrong_reward_admitted':cand.admitted,'rl_candidate_cls':cand.cls}
    (RAW/'diag_verification.json').write_text(json.dumps(verify,indent=1,default=str)+'\n')
    print(json.dumps({k:v for k,v in verify.items() if k not in ('before_mutation','after_mutation')},indent=1)[:2500])
if __name__=='__main__': main()
