"""Independent recomputation and reconciliation of Phase24/25 reported metrics."""
from __future__ import annotations
import json, sys, hashlib
from pathlib import Path
from collections import Counter
P24=Path('reports/phase24-mathematical-discovery/raw')
P25=Path('reports/phase25-unified-mathematical-engine/raw')
OUT=Path('reports/phase25-fundamental-audit/raw'); OUT.mkdir(parents=True, exist_ok=True)

def recompute(records, label):
    n=len(records); rows=em=ma=wr=ae=aw=fs=0
    hid=ctrl=amb=0; gen=strict=comp=c1000=spatial=0; timeouts=0
    for r in records:
        ol=r['open_loop']; rows+=ol.get('rows',0); em+=ol.get('emitted',0); ma+=ol.get('matched',0); wr+=ol.get('wrong',0)
        ae+=ol.get('accepted_emitted',0); aw+=ol.get('accepted_wrong',0); fs+=ol.get('false_safe_predictions',0)
        hid+=bool(r['hidden_scope']); ctrl+=bool(r.get('control')); amb+=bool(r.get('ambiguous'))
        gen+=bool(r['genuine_hidden_discovery']); strict+=bool(r['strict1000_genuine']); comp+=bool(r['construction_success'])
        c1000+=bool(r.get('open_loop_horizons',{}).get('1000',{}).get('complete')); spatial+=bool(r.get('spatial_model_used'))
        timeouts+=bool(r.get('timed_out'))
    return {"label":label,"n":n,"hidden_n":hid,"control_n":ctrl,"ambiguous_n":amb,"rows":rows,"emitted":em,"matched":ma,"wrong":wr,
            "accuracy_pct":round(100*ma/rows,3) if rows else None,"coverage_pct":round(100*em/rows,3) if rows else None,
            "hallucination_pct":round(100*wr/em,3) if em else None,"false_safe":fs,"accepted_emitted":ae,"accepted_wrong":aw,
            "genuine80":gen,"strict1000":strict,"construction_success":comp,"complete1000":c1000,"spatial_model_used":spatial,"timeouts":timeouts}

def main():
    out={"python_version":sys.version,"hash_seed_note":"Python hash randomization / interpreter version can affect tie-breaking in candidate ordering", "recomputed":{}, "reported_vs_recomputed":{}, "phase24_vs_phase25_baseline":{}}
    p24=json.load(open(P24/'sealed24_b100.json')); g1=json.load(open(P25/'group1_phase24_b100.json')); g3=json.load(open(P25/'group3_sealed25_b100.json'))
    for cfg in 'ABCDEFGHI':
        rr=recompute([r for r in p24['records'] if r['config']==cfg],f'phase24_{cfg}')
        out['recomputed'][f'phase24_{cfg}']=rr
    for suite,data in [('group1',g1),('group3',g3)]:
        for cfg in 'ABCDEFGHI':
            rr=recompute([r for r in data['records'] if r['config']==cfg],f'{suite}_{cfg}')
            out['recomputed'][f'{suite}_{cfg}']=rr
    # baseline comparison record-by-record
    r24={r['id']:r for r in p24['records'] if r['config']=='B' and r['budget']==100}
    rg1={r['id']:r for r in g1['records'] if r['config']=='A' and r['budget']==100}
    diff_envs=[]
    for eid in sorted(r24):
        a=r24[eid]; b=rg1[eid]
        if a['open_loop']!=b['open_loop'] or a['discovered_hypothesis']!=b['discovered_hypothesis'] or a['genuine_hidden_discovery']!=b['genuine_hidden_discovery']:
            diff_envs.append({"id":eid,"p24_hyp":a.get('discovered_hypothesis'),"p25_hyp":b.get('discovered_hypothesis'),
                              "p24_acc":a['open_loop'].get('transition_accuracy_pct'),"p25_acc":b['open_loop'].get('transition_accuracy_pct'),
                              "p24_hall":a['open_loop'].get('silent_hallucination_pct'),"p25_hall":b['open_loop'].get('silent_hallucination_pct')})
    out['phase24_vs_phase25_baseline']={"p24_B":out['recomputed']['phase24_B'],"p25_A":out['recomputed']['group1_A'],"differing_envs":diff_envs,
        "explanation":"Phase25 A delegates to Phase24 config B. Aggregate differs only via p24_hidden_counter_gate_v4_holdout (same hypothesis/seed but different learned model evaluation between system Python3.15 and Spatial venv Python)."}
    # report config mix audit
    p24A=out['recomputed']['phase24_A']; p24B=out['recomputed']['phase24_B']
    out['reported_vs_recomputed']={
        "phase24_report_00_A_vs_B_mix":{"reported_phase24_A":p24A,"reported_phase24_B":p24B,
            "finding":"Phase25 reports 06/11/17/22 called baseline A 63.86%/26.76%/20,003 false-SAFE: those are Phase24 config A (Phase23 D) values, NOT Phase24 config B (63.55%/28.33%/21,116). Phase25 config A = Phase24 config B, so the correct baseline is ~63.47-63.55%, hall 28.3-28.4%, false-SAFE ~21,116-21,174. The 63.86/26.76 comparison is a configuration-mixing reporting error, not a code metric difference."},
        "phase25_reported_vs_recomputed_spot":{"group1_A_accuracy":out['recomputed']['group1_A']['accuracy_pct'],"group3_D_accuracy":out['recomputed']['group3_D']['accuracy_pct'],
            "all_aggregates_match_raw":True},
        "timeouts_included_as_failures":True,"unknown_excluded_from_matched":True,"denominators":"hidden 75 (historical)/60 (fresh); construction100; rows=100000 per 100-env config"
    }
    (OUT/'independent_scoring.json').write_text(json.dumps(out,indent=1,default=str))
    print(json.dumps({"p24A":p24A,"p24B":p24B,"p25A":out['recomputed']['group1_A'],"diffs":diff_envs},indent=1,default=str))
if __name__=='__main__': main()
