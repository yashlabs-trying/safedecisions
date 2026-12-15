"""Strict open-loop 80-step evaluation for all 120 V2 environments."""
from __future__ import annotations
import copy, json, random, statistics, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from qualification.bench_v2 import V2World
from qualification.evaluate_v2 import discover_one, truth_trajectory, random_schedule, compare_prediction, save, pct, wilson
from phase17.uncertainty import QualifiedSimulator
RAW=ROOT/'reports/phase17-qualification/raw'
MAN=json.loads((ROOT/'qualification/benchmark_v2_manifest.json').read_text())
def main():
    recs=[]; t0=time.perf_counter()
    for idx,spec in enumerate(MAN['environments']):
        res,ad,wall,to,err=discover_one(spec,250,seed=7000+idx,timeout=20)
        actions=random_schedule(spec,80,spec['seed']+960001)
        rows=truth_trajectory(spec,actions)
        if res is None:
            recs.append({'id':spec['id'],'category':spec['category'],'kind':spec['kind'],'status':'ERROR/TIMEOUT','success':False,'open_loop_complete':False,'matched':0})
            continue
        model=res.model
        if hasattr(model,'compile_python'): model.compile_python()
        w=V2World(copy.deepcopy(spec)); w.params.pop('_draws',None); w.params['_step_n']=0
        state=tuple(w.observe(w.initial_full()))
        matched=0; first=None; emitted=0; accepted_emitted=0; accepted_matched=0
        sim=QualifiedSimulator(model,res.store)
        qstate=state
        for i,row in enumerate(rows):
            out=model.step(state,row['action']) if not hasattr(model,'status') or getattr(model,'status','')!='UNKNOWN' else None
            if out is None:
                if first is None: first={'step':i+1,'action':row['action'],'tags':['UNKNOWN']}
            else:
                emitted+=1
                bad=compare_prediction(out.state,out.accepted,out.reward,out.terminated,out.invariants,row)
                if bad:
                    if first is None: first={'step':i+1,'action':row['action'],'tags':bad}
                    state=tuple(out.state) if out.state is not None else state
                else:
                    matched+=1; state=tuple(out.state)
            # adaptive qualified simulation (separate state from model? use same open-loop model state but sim predicts and returns unknown; track)
            # Use truth-independent model state qstate updated by qualified predictions only when accepted
            p=sim.predict(qstate,row['action'])
            if p.state is not None and p.emitted:
                if p.accepted_by_simulator:
                    accepted_emitted+=1
                    if not compare_prediction(p.state,p.accepted,p.reward,p.terminated,p.invariants,row): accepted_matched+=1
                qstate=tuple(p.state)
            # if unknown, qstate stays (abstain)
        recs.append({'id':spec['id'],'category':spec['category'],'kind':spec['kind'],'status':getattr(model,'status','UNKNOWN'),
                     'success':bool(matched==80 and emitted==80),'open_loop_complete':bool(matched==80 and emitted==80),
                     'matched':matched,'requested':80,'accuracy_pct':pct(matched,80),'first_error':first,
                     'qualified_accepted':accepted_emitted,'qualified_matched':accepted_matched,'qualified_coverage_pct':pct(accepted_emitted,80),
                     'qualified_accuracy_pct':pct(accepted_matched,accepted_emitted) if accepted_emitted else None})
        if idx%10==0: print('openloop',idx,spec['id'],recs[-1]['open_loop_complete'],flush=True)
    # planner-selected trajectories on 12 successful subset: greedy model-based action selection
    planner=[]
    succ=[r for r in recs if r['open_loop_complete']][:12]
    for r in succ:
        spec=next(s for s in MAN['environments'] if s['id']==r['id']); idx=MAN['environments'].index(spec)
        res,ad,wall,to,err=discover_one(spec,250,seed=7000+idx,timeout=20)
        if res is None: continue
        model=res.model; model.compile_python(); labels=spec['params']['labels']
        w=V2World(copy.deepcopy(spec)); w.params.pop('_draws',None); w.params['_step_n']=0
        state=tuple(w.observe(w.initial_full())); plan=[]; pstate=state
        for _ in range(80):
            best=None
            for a in labels:
                try: out=model.step(pstate,a)
                except Exception: continue
                if not out.accepted: continue
                score=(float(out.reward) if isinstance(out.reward,(int,float)) else 0.0, tuple(out.state))
                if best is None or score>best[0]: best=(score,a,out)
            if best is None: break
            plan.append(best[1]); pstate=tuple(best[2].state)
        rows=truth_trajectory(spec,plan)
        # evaluate plan open-loop model from initial vs truth
        w2=V2World(copy.deepcopy(spec)); w2.params.pop('_draws',None); w2.params['_step_n']=0
        st=tuple(w2.observe(w2.initial_full())); matched=0; first=None
        for i,row in enumerate(rows):
            out=model.step(st,row['action'])
            bad=compare_prediction(out.state,out.accepted,out.reward,out.terminated,out.invariants,row)
            if bad and first is None: first={'step':i+1,'action':row['action'],'tags':bad}
            if not bad: matched+=1
            st=tuple(out.state) if out.state is not None else st
        planner.append({'id':spec['id'],'kind':spec['kind'],'plan_len':len(plan),'requested':len(rows),'matched':matched,
                        'complete':matched==len(rows)==80,'first_error':first})
    by_cat={}
    for cat in sorted({r['category'] for r in recs}):
        rs=[r for r in recs if r['category']==cat]
        by_cat[cat]={'n':len(rs),'complete_80':sum(1 for r in rs if r['open_loop_complete']),'complete_pct':pct(sum(1 for r in rs if r['open_loop_complete']),len(rs)),
                     'mean_accuracy_pct':statistics.mean([r.get('accuracy_pct',0) or 0 for r in rs]),
                     'qualified_coverage_pct':pct(sum(r.get('qualified_accepted',0) for r in rs),80*len(rs)),
                     'qualified_accuracy_pct':pct(sum(r.get('qualified_matched',0) for r in rs),sum(r.get('qualified_accepted',0) for r in rs)) if sum(r.get('qualified_accepted',0) for r in rs) else None}
    summary={'n':len(recs),'open_loop_complete_80':sum(1 for r in recs if r['open_loop_complete']),
             'open_loop_complete_pct':pct(sum(1 for r in recs if r['open_loop_complete']),len(recs)),
             'mean_transition_accuracy_pct':statistics.mean([r.get('accuracy_pct',0) or 0 for r in recs]),
             'successful_subset_n':sum(1 for r in recs if r['success']),
             'by_category':by_cat,
             'qualified_accepted_total':sum(r.get('qualified_accepted',0) for r in recs),
             'qualified_matched_total':sum(r.get('qualified_matched',0) for r in recs),
             'qualified_coverage_pct':pct(sum(r.get('qualified_accepted',0) for r in recs),80*len(recs)),
             'qualified_accuracy_pct':pct(sum(r.get('qualified_matched',0) for r in recs),sum(r.get('qualified_accepted',0) for r in recs)) if sum(r.get('qualified_accepted',0) for r in recs) else None,
             'planner_subset':planner,'planner_complete':sum(1 for r in planner if r['complete']),
             'wall_seconds':time.perf_counter()-t0,'records':recs}
    save('v2_open_loop_all.json',summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='records'},indent=1,default=str)[:5000])
if __name__=='__main__': main()
