"""Phase26 fresh selection benchmark over frozen Phase25 D candidate populations on 30 new sealed26 envs."""
from __future__ import annotations
import json,time,random
from pathlib import Path
from phase26.dual_common import *
from phase26.aami import run_selector, model_complexity
from phase26 import sealed26 as S26
OUT=Path('reports/phase26-active-model-identification/raw'); OUT.mkdir(parents=True,exist_ok=True)
def main():
    t0=time.perf_counter(); methods=['A_original','B_random','C_simplest','F_pairwise','I_aami','J_oracle']; budgets=[0,25,100]
    results=[]; envs=[]; cache={}
    for idx,spec in enumerate(S26.SPECS):
        eid=spec['id']; res,timed,err=build_candidates_generic(eid,spec,S26.make_world,budget=100,timeout=2.5,seed=2026+idx*53)
        if res is None:
            envs.append({'id':eid,'kind':spec['kind'],'category':spec['category'],'hidden_scope':spec['hidden_scope'],'error':err or 'timeout','timed_out':timed,'candidates':0}); continue
        prev=getattr(res,'phase25_prev_model',None); spat=getattr(res,'phase25_spatial_model',None)
        models=[]; names=[]
        if prev is not None: models.append(prev); names.append('symbolic_prev')
        if spat is not None and spat is not prev: models.append(spat); names.append('spatial_difference')
        if not models: models=[res.model]; names=['original_final']
        labels=list(S26.make_world(eid).labels()); n_obs=spec['observe_n']; sched_seed=920000+idx*137
        evals=[]
        for m in models:
            ol=eval_model_generic(m,eid,S26.make_world,sched_seed,n_obs)
            evals.append({'complete80':bool(ol.get('horizons',{}).get('80',{}).get('complete')),'complete1000':bool(ol.get('horizons',{}).get('1000',{}).get('complete')),'accuracy':ol.get('transition_accuracy_pct'),'coverage':ol.get('coverage_pct')})
        orig_idx=0
        for i,m in enumerate(models):
            if m is res.model: orig_idx=i; break
        if any(e['complete80'] for e in evals): oracle_idx=max([i for i,e in enumerate(evals) if e['complete80']],key=lambda i:(evals[i]['complete1000'],evals[i]['accuracy'] or 0))
        else: oracle_idx=max(range(len(evals)),key=lambda i:(evals[i]['complete1000'],evals[i]['accuracy'] or 0))
        envs.append({'id':eid,'kind':spec['kind'],'category':spec['category'],'hidden_scope':spec['hidden_scope'],'split':spec['split'],'n_candidates':len(models),'candidate_names':names,'complexities':[model_complexity(m) for m in models],'evals':evals,'original_choice':orig_idx,'oracle_choice':oracle_idx,'oracle_complete80':any(e['complete80'] for e in evals),'timed_out':timed,'error':err})
        for b in budgets:
            for method in methods:
                if method=='A_original': sel=orig_idx; rlog={'selected':sel,'actions':0,'resets':0,'experiments':0,'elapsed':0,'log':[{'event':'original_D'}]}
                elif method=='B_random': sel=random.Random(eid+str(b)).randrange(len(models)); rlog={'selected':sel,'actions':0,'resets':0,'experiments':0,'elapsed':0,'log':[]}
                elif method=='C_simplest': sel=min(range(len(models)),key=lambda i:(model_complexity(models[i]),i)); rlog={'selected':sel,'actions':0,'resets':0,'experiments':0,'elapsed':0,'log':[]}
                elif method=='J_oracle': sel=oracle_idx; rlog={'selected':sel,'actions':0,'resets':0,'experiments':0,'elapsed':0,'log':[]}
                else:
                    # if one candidate no selection needed; if two run aami selector
                    rlog=run_selector('pairwise' if method=='F_pairwise' else 'aami',models,labels,n_obs,S26.make_world(eid),eid,b,cache)
                    sel=rlog.get('selected')
                sel_eval=evals[sel] if sel is not None else {'complete80':False,'complete1000':False,'accuracy':0.0,'coverage':0.0}
                results.append({'id':eid,'kind':spec['kind'],'category':spec['category'],'hidden_scope':spec['hidden_scope'],'budget':b,'method':method,'selected':sel,'selected_eval':sel_eval,'n_candidates':len(models),'actions_used':rlog.get('actions',0),'resets':rlog.get('resets',0),'experiments':rlog.get('experiments',0),'elapsed':rlog.get('elapsed',0.0),'log':rlog.get('log',[]),'oracle_complete80':any(e['complete80'] for e in evals),'oracle_choice':oracle_idx,'false_selection':bool(sel is not None and not sel_eval['complete80'] and any(e['complete80'] for e in evals)),'correct_abstention':bool(sel is None and not any(e['complete80'] for e in evals)),'unnecessary_abstention':bool(sel is None and any(e['complete80'] for e in evals))})
        print('FRESH',idx,eid,'cands',len(models),'evals',[(e['complete80'],round(e['accuracy'] or 0,1)) for e in evals],'to',timed,flush=True)
    out={'schema':'phase26_fresh_selection_v1','manifest':S26.manifest(),'note':'30 new-seed sealed26 instances (target100 not met; time-limited staged qualification); candidate populations from frozen Phase25 D; selection only; real experiment actions charged; eval schedules independent.','budgets':budgets,'methods':methods,'environments':envs,'records':results,'elapsed_seconds':round(time.perf_counter()-t0,2)}
    (OUT/'fresh_selection_results.json').write_text(json.dumps(out,indent=1,default=str))
    agg={}
    for m in methods:
        agg[m]={}
        for b in budgets:
            rr=[r for r in results if r['method']==m and r['budget']==b]
            n=len(rr); sel=[r for r in rr if r['selected'] is not None]
            agg[m][str(b)]={'n':n,'selected':len(sel),'complete80':sum(r['selected_eval']['complete80'] for r in rr),'complete1000':sum(r['selected_eval']['complete1000'] for r in rr),'false_selection':sum(r['false_selection'] for r in rr),'correct_abstention':sum(r['correct_abstention'] for r in rr),'unnecessary_abstention':sum(r['unnecessary_abstention'] for r in rr),'actions_total':sum(r['actions_used'] for r in rr),'actions_mean':round(sum(r['actions_used'] for r in rr)/max(1,n),2),'accuracy_mean_selected':round(sum(r['selected_eval']['accuracy'] for r in sel)/max(1,len(sel)),2)}
    out['aggregate']=agg; (OUT/'fresh_selection_results.json').write_text(json.dumps(out,indent=1,default=str))
    for m in methods: print(m,{b:(agg[m][str(b)]['complete80'],agg[m][str(b)]['selected'],agg[m][str(b)]['false_selection'],agg[m][str(b)]['correct_abstention'],agg[m][str(b)]['actions_mean']) for b in budgets})
    print('elapsed',out['elapsed_seconds'])
if __name__=='__main__': main()
