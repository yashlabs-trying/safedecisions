"""Primary Phase26 fixed-candidate active selection experiment on the historical 21 dual-model subset."""
from __future__ import annotations
import json, time, os, statistics
from pathlib import Path
from phase26.dual_common import *
from phase26.aami import run_selector, model_complexity, find_disagreement, dedup_population
OUT=Path('reports/phase26-active-model-identification/raw'); OUT.mkdir(parents=True,exist_ok=True)
BUDGETS=[0,5,10,25,50,100]
METHODS=['A_original','B_random','C_simplest','D_existing_validation','E_qbc','F_pairwise','G_collision','H_reachability','I_aami','J_oracle']
def main():
    raw=get_dual_ids(); results=[]; env_summaries=[]; cache={}; t0=time.perf_counter()
    for ri,r in enumerate(raw):
        eid=r['id']; idx=next(i for i,s in enumerate(S.SPECS) if s['id']==eid); spec=S.make_world(eid).spec
        # rebuild original Phase25 D result/candidates with frozen implementation
        spec_obj,res,timed,err=build_candidates(eid,idx,budget=100,timeout=3.0)
        if res is None or getattr(res,'phase25_prev_model',None) is None or getattr(res,'phase25_spatial_model',None) is None:
            env_summaries.append({'id':eid,'error':'candidate_rebuild_failed','timed_out':timed,'err':err}); continue
        prev=res.phase25_prev_model; spat=res.phase25_spatial_model; models=[prev,spat]
        n_obs=spec_obj["observe_n"]; labels=list(S.make_world(eid).labels())
        evals=[]
        for m in models:
            ol=eval_model(m,eid,idx,n_obs); evals.append({'complete80':bool(ol.get('horizons',{}).get('80',{}).get('complete')),'complete1000':bool(ol.get('horizons',{}).get('1000',{}).get('complete')),'accuracy':ol.get('transition_accuracy_pct'),'coverage':ol.get('coverage_pct')})
        # original final model eval (res.model)
        if res.model is prev: orig_idx=0
        elif res.model is spat: orig_idx=1
        else:
            ol=eval_model(res.model,eid,idx,n_obs); orig_idx=None; orig_eval={'complete80':bool(ol.get('horizons',{}).get('80',{}).get('complete')),'complete1000':bool(ol.get('horizons',{}).get('1000',{}).get('complete')),'accuracy':ol.get('transition_accuracy_pct'),'coverage':ol.get('coverage_pct')}
        # oracle choice
        if any(e['complete80'] for e in evals):
            oracle_idx=max([i for i,e in enumerate(evals) if e['complete80']], key=lambda i:(evals[i]['complete1000'], evals[i]['accuracy'] or 0))
        else:
            oracle_idx=max(range(len(evals)), key=lambda i:(evals[i]['complete1000'], evals[i]['accuracy'] or 0))
        # check reproduction of raw dual eval
        reproduced=(evals[0]['complete80']==r['dual_eval']['prev80'] and evals[1]['complete80']==r['dual_eval']['spatial80'])
        env_summaries.append({'id':eid,'kind':r['kind'],'n_obs':n_obs,'n_actions':len(labels),'candidate_names':['symbolic_prev','spatial_difference'],
            'evals':evals,'original_final_choice':orig_idx,'original_final_eval':evals[orig_idx] if orig_idx is not None else orig_eval,
            'oracle_choice':oracle_idx,'oracle_complete80':any(e['complete80'] for e in evals),'oracle_complete1000':any(e['complete1000'] for e in evals),
            'raw_dual_eval':r['dual_eval'],'dual_eval_reproduced':reproduced,'complexities':[model_complexity(m) for m in models],
            'prev_validated_latent':bool(res.metrics.get('validated_latent_discovery'))})
        # selectors
        for b in BUDGETS:
            for method in METHODS:
                if method=='A_original':
                    sel=orig_idx; rlog={'selected':sel,'actions':0,'resets':0,'experiments':0,'log':[{'event':'original_phase25_D_selector'}],'elapsed':0.0}
                elif method=='B_random':
                    idx2=select_static_index(models,'random',eid,b); rlog={'selected':idx2,'actions':0,'resets':0,'experiments':0,'log':[{'event':'random'}],'elapsed':0.0}
                elif method=='C_simplest':
                    idx2=select_static_index(models,'simplest',eid,b); rlog={'selected':idx2,'actions':0,'resets':0,'experiments':0,'log':[{'event':'simplest'}],'elapsed':0.0}
                elif method=='D_existing_validation':
                    idx2=select_static_index(models,'existing_validation',eid,b); rlog={'selected':idx2,'actions':0,'resets':0,'experiments':0,'log':[{'event':'existing_validation_static'}],'elapsed':0.0}
                elif method=='J_oracle':
                    rlog={'selected':oracle_idx,'actions':0,'resets':0,'experiments':0,'log':[{'event':'oracle'}],'elapsed':0.0}
                else:
                    method_map={'E_qbc':'pairwise','F_pairwise':'pairwise','G_collision':'collision','H_reachability':'reachability','I_aami':'aami'}
                    rlog=run_selector(method_map[method],models,labels,n_obs,S.make_world(eid),eid,b,cache)
                sel=rlog.get('selected')
                if sel is None:
                    sel_eval={'complete80':False,'complete1000':False,'accuracy':0.0,'coverage':0.0}
                else:
                    sel_eval=evals[sel]
                results.append({'id':eid,'kind':r['kind'],'budget':b,'method':method,'selected':sel,'selected_name':None if sel is None else ['symbolic_prev','spatial_difference'][sel],
                    'selected_eval':sel_eval,'actions_used':rlog.get('actions',0),'resets':rlog.get('resets',0),'experiments':rlog.get('experiments',0),
                    'elapsed':rlog.get('elapsed',0.0),'log':rlog.get('log',[]),'oracle_complete80':any(e['complete80'] for e in evals),'oracle_choice':oracle_idx,
                    'correct_abstention':bool(sel is None and not any(e['complete80'] for e in evals)),
                    'unnecessary_abstention':bool(sel is None and any(e['complete80'] for e in evals)),
                    'false_selection':bool(sel is not None and not sel_eval['complete80'] and any(e['complete80'] for e in evals))})
        print('ENV',ri,eid,'evals',[(e['complete80'],e['complete1000'],round(e['accuracy'] or 0,1)) for e in evals],'orig',orig_idx,'oracle',oracle_idx,'dualrepro',reproduced,flush=True)
    out={'schema':'phase26_dual_fixed_candidate_v1','source':'Phase25 group3 D dual_eval 21-env subset','candidate_policy':'candidates rebuilt once from frozen Phase25 D implementation and frozen for all selectors/budgets; real experiments start from fresh world initial state/reset and charge all actions; final evaluation schedule independent',
         'budgets':BUDGETS,'methods':METHODS,'env_summaries':env_summaries,'records':results,'elapsed_seconds':round(time.perf_counter()-t0,2)}
    (OUT/'dual_selection_results.json').write_text(json.dumps(out,indent=1,default=str))
    # aggregate
    agg={}
    for method in METHODS:
        agg[method]={}
        for b in BUDGETS:
            rr=[r for r in results if r['method']==method and r['budget']==b]
            n=len(rr); sel=[r for r in rr if r['selected'] is not None]
            agg[method][str(b)]={'n':n,'selected':len(sel),'complete80':sum(r['selected_eval']['complete80'] for r in rr),
                'complete1000':sum(r['selected_eval']['complete1000'] for r in rr),'accuracy_mean':round(sum(r['selected_eval']['accuracy'] for r in sel)/max(1,len(sel)),2),
                'correct_abstention':sum(r['correct_abstention'] for r in rr),'unnecessary_abstention':sum(r['unnecessary_abstention'] for r in rr),
                'false_selection':sum(r['false_selection'] for r in rr),'actions_total':sum(r['actions_used'] for r in rr),'actions_mean':round(sum(r['actions_used'] for r in rr)/max(1,n),2),
                'resets_total':sum(r['resets'] for r in rr),'experiments_total':sum(r['experiments'] for r in rr),'elapsed_total':round(sum(r['elapsed'] for r in rr),3)}
    out['aggregate']=agg
    (OUT/'dual_selection_results.json').write_text(json.dumps(out,indent=1,default=str))
    print('AGG'); 
    for m in METHODS:
        print(m,{b:(agg[m][str(b)]['complete80'],agg[m][str(b)]['selected'],agg[m][str(b)]['false_selection'],agg[m][str(b)]['correct_abstention'],agg[m][str(b)]['unnecessary_abstention'],agg[m][str(b)]['actions_mean']) for b in BUDGETS})
    print('elapsed',out['elapsed_seconds'])
def select_static_index(models,method,eid,b):
    if method=='random':
        import random
        return random.Random(eid+str(b)).randrange(len(models))
    # simplest / existing_validation: lower complexity, then index0
    return min(range(len(models)),key=lambda i:(model_complexity(models[i]),i))
if __name__=='__main__': main()
