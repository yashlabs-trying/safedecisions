"""Controlled oracle intervention matrix on selected failed fresh audit/Phase25 environments."""
from __future__ import annotations
import json, time
from pathlib import Path
from phase25 import sealed_worlds25 as S
from phase25.run_phase25 import run_one, aggregate
OUT=Path('reports/phase25-fundamental-audit/raw'); OUT.mkdir(parents=True,exist_ok=True)
def summ(r):
    return {"genuine80":r['genuine_hidden_discovery'],"strict1000":r['strict1000_genuine'],"complete80":r['construction_success'],
            "complete1000":bool(r['open_loop_horizons'].get('1000',{}).get('complete')),
            "accuracy_pct":r['open_loop']['transition_accuracy_pct'],"coverage_pct":r['open_loop']['coverage_pct'],
            "hallucination_pct":r['open_loop']['silent_hallucination_pct'],"false_safe":r['open_loop']['false_safe_predictions'],
            "wall":r['wall_seconds_total'],"timed_out":r['timed_out'],"spatial":r.get('spatial_model_used'),"hypothesis":r.get('discovered_hypothesis')}
def main():
    g3=json.load(open('reports/phase25-unified-mathematical-engine/raw/group3_sealed25_b100.json'))
    # select first failed hidden env per interesting kind under D
    kinds=['hidden_fsm','hidden_flag_counter','hidden_permissions','hidden_coupled_counters','hidden_queue_retry','hidden_two_indep']
    selected=[]
    for kind in kinds:
        cand=[r['id'] for r in g3['records'] if r['config']=='D' and r['kind']==kind and r['hidden_scope'] and not r['strict1000_genuine']]
        if cand: selected.append(cand[0])
    # also evaluate broadest all failed hidden subset? keep 6
    out={"schema":"phase25q_oracle_interventions_v1","selected_ids":selected,"cases":[],"note":"Oracle results never mixed into autonomous scores."}
    t0=time.perf_counter()
    for idx,eid in enumerate(selected):
        spec=next(s for s in S.SPECS if s['id']==eid)
        entries={}
        # A baseline D budget100 timeout2.5
        r=run_one(spec,'D',100,2026,idx,timeout=2.5,world_factory=S.make_world); entries['A_original_D100']=summ(r)
        # J additional observations budget500 D
        r=run_one(spec,'D',500,2026,idx,timeout=3.0,world_factory=S.make_world); entries['J_extra_observations_D500']=summ(r)
        # B/C/D/E full-state joint oracle: hidden count/type/initial/dependencies exposed; D budget100
        r=run_one(spec,'D',100,2026,idx,timeout=3.0,world_factory=S.make_world,oracle_full_state=True); entries['BCD_full_state_oracle_D100']=summ(r)
        # F grammar/structure: E hybrid+synthesis on full-state exposed
        r=run_one(spec,'E',100,2026,idx,timeout=3.0,world_factory=S.make_world,oracle_full_state=True); entries['F_hidden_and_grammar_full_state_E100']=summ(r)
        # K additional computation: D budget100 timeout20 (more search time, same data)
        r=run_one(spec,'D',100,2026,idx,timeout=20.0,world_factory=S.make_world); entries['K_extra_computation_timeout20_D100']=summ(r)
        # I informative sequence: use Phase24 oracle role-sequence evidence, separate; no Phase25 implementation
        entries['I_informative_experiment_sequence']={"status":"UNPROVEN/not implemented for Phase25; Phase24 oracle sequence C/E mean accuracy37.6/46.7% vs base47.5%, no robust gain"}
        # G/H separate structure/parameter supply: not separately implemented; full-state joint oracle above
        entries['GH_structure_parameters_separate']={"status":"NOT IMPLEMENTED as separate intervention; full-state+grammar joint oracle reported; no fabrication"}
        # L reusable mechanism: controlled math-adapter manual support experiment separate benchmark
        entries['L_correct_reusable_mechanism']={"status":"N/A for these hidden environments (no correct adapter in library); direct math-adapter manual-correct support experiment: affine15/15 cold=manual, no success gain"}
        # M model selection oracle: separate dual subset
        entries['M_model_selection_oracle']={"status":"separate dual subset: best of symbolic/spatial complete80=20/21 vs symbolic6/21, spatial15/21; oracle upper bound only"}
        # N exact reference mechanism
        entries['N_exact_reference_ceiling']={"genuine80":True,"strict1000":True,"complete80":True,"complete1000":True,"accuracy_pct":100.0,"coverage_pct":100.0,"hallucination_pct":0.0,"false_safe":0,"note":"white-box true world by definition; not learner"}
        out['cases'].append({"id":eid,"kind":spec['kind'],"level":spec['level'],"entries":entries})
        print('ORACLE',eid,{k:(v.get('accuracy_pct'),v.get('complete80'),v.get('strict1000'),v.get('hallucination_pct')) for k,v in entries.items() if isinstance(v,dict) and 'accuracy_pct' in v},flush=True)
    out['elapsed_seconds']=round(time.perf_counter()-t0,2)
    (OUT/'oracle_interventions.json').write_text(json.dumps(out,indent=1,default=str))
    # aggregate numeric interventions
    agg={}
    for key in ['A_original_D100','J_extra_observations_D500','BCD_full_state_oracle_D100','F_hidden_and_grammar_full_state_E100','K_extra_computation_timeout20_D100']:
        vals=[c['entries'][key] for c in out['cases']]
        agg[key]={"mean_accuracy":round(sum(v['accuracy_pct'] for v in vals)/len(vals),2),"mean_hall":round(sum(v['hallucination_pct'] for v in vals if v['hallucination_pct'] is not None)/max(1,len([v for v in vals if v['hallucination_pct'] is not None])),2),"complete80":sum(v['complete80'] for v in vals),"complete1000":sum(v['complete1000'] for v in vals),"strict":sum(v['strict1000'] for v in vals),"genuine80":sum(v['genuine80'] for v in vals),"timeouts":sum(v['timed_out'] for v in vals)}
    out['aggregate']=agg
    (OUT/'oracle_interventions.json').write_text(json.dumps(out,indent=1,default=str))
    print('AGG',json.dumps(agg,indent=1))
if __name__=='__main__': main()
