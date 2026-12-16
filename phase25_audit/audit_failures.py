"""Failure, verification, hallucination and horizon audits from frozen raw records."""
from __future__ import annotations
import json, re
from pathlib import Path
from collections import Counter, defaultdict
from phase24 import sealed_worlds24 as Q
from phase25 import sealed_worlds25 as S
OUT=Path('reports/phase25-fundamental-audit/raw'); OUT.mkdir(parents=True,exist_ok=True)
P25=Path('reports/phase25-unified-mathematical-engine/raw')
def fam(h): return (h or '').split('[')[0]
def expected(kind):
    m={'hidden_counter_bonus':{'counter_inc_reset','counter_inc_cap_reset','counter_inc_two_resets'},'hidden_counter_gate':{'counter_inc_reset','counter_inc_cap_reset','counter_inc_two_resets'},'hidden_rare_threshold':{'counter_inc_reset','counter_inc_cap_reset','counter_inc_two_resets'},'hidden_misleading_offset':{'counter_inc_reset','counter_inc_two_resets'},'hidden_countdown':{'delay_timer'},'hidden_delayed_pulse':{'delay_timer'},'hidden_mod':{'mode_cycle'},'hidden_flag_counter':{'guarded_flag_counter','flag_counter'},'hidden_two_indep':{'counter_pair_independent'},'hidden_coupled_counters':{'counter_pair_coupled'},'hidden_permissions':{'guarded_two_flags'},'hidden_state_alias':{'flag_counter','composed','guarded_flag_counter'},'hidden_composed_cf':{'flag_counter','composed','guarded_flag_counter','counter_inc_reset','counter_inc_two_resets'},'hidden_fsm':{'mode_cycle','composed'},'hidden_queue_retry':{'counter_pair_coupled','delay_timer','composed'}}
    return m.get(kind,set())
def specs(mod): return {s['id']:s for s in mod.SPECS}
specs_by={'phase24':specs(Q),'sealed25':specs(S)}
def main():
    g1=json.load(open(P25/'group1_phase24_b100.json')); g3=json.load(open(P25/'group3_sealed25_b100.json'))
    out={}
    records={'group1':('phase24',g1['records']),'group3':('sealed25',g3['records'])}
    # verification audit
    ver={}
    for suite,(sname,rs) in records.items():
        for cfg in 'ABCDEFGHI':
            rr=[r for r in rs if r['config']==cfg and r['hidden_scope']]
            val=[r for r in rr if r['validated_latent_discovery'] and r['latent_used']]
            false=[r for r in val if not r['strict1000_genuine']]
            steps=[]; cert_false=0
            for r in false:
                fe=(r.get('open_loop',{}).get('first_failure') or {})
                if fe.get('step') is not None: steps.append(fe['step'])
                if r.get('certificate_valid'): cert_false+=1
            ver[f'{suite}_{cfg}']={"hidden_n":len(rr),"validated_latent_used":len(val),"strict1000":sum(r['strict1000_genuine'] for r in val),
                "false_approvals":len(false),"false_approval_pct":round(100*len(false)/max(1,len(val)),1),
                "false_with_certificate_valid":cert_false,
                "first_failure_step_median":sorted(steps)[len(steps)//2] if steps else None,"first_failure_steps":steps[:30],
                "n_timeouts":sum(r['timed_out'] for r in rr),
                "note":"validated latent used + complete80 but not strict1000 counted false approval for long-horizon; some complete1000 may still be behaviorally equivalent not true structure"}
    out['verification_audit']=ver
    # hallucination weighted root cause for strongest combined D and hybrid E
    root={}
    for suite,(sname,rs) in records.items():
        sp=specs_by[sname]
        for cfg in ['A','D','E','I']:
            by=defaultdict(lambda:{'accepted_wrong':0,'wrong':0,'emitted':0,'rows':0,'envs':0})
            for r in rs:
                if r['config']!=cfg or r['open_loop']['accepted_wrong']==0: continue
                kind=r['kind']; cat=r['category']; spec=sp[r['id']]
                hd=len(spec.get('initial',()))-spec.get('observe_n',0)
                if r.get('ambiguous'): cause='environmental ambiguity/stochastic or unsupported'
                elif r.get('control'):
                    if not r['construction_success']: cause='incorrect mathematical rule (observable control search failure)'
                    else: cause='other/unspecified'
                elif r.get('timed_out'): cause='computational timeout/partial model'
                elif fam(r.get('discovered_hypothesis')) in expected(kind) and r['genuine_hidden_discovery']:
                    cause='structure matched but long-horizon/parameter/initial error'
                elif fam(r.get('discovered_hypothesis')) in expected(kind):
                    cause='incorrect parameter/initial or hidden update in matching structure'
                else:
                    cause='missing hidden variable or incorrect proxy representation'
                a=by[cause]; a['accepted_wrong']+=r['open_loop']['accepted_wrong']; a['wrong']+=r['open_loop']['wrong']; a['emitted']+=r['open_loop']['emitted']; a['rows']+=r['open_loop']['rows']; a['envs']+=1
            total=sum(v['accepted_wrong'] for v in by.values())
            root[f'{suite}_{cfg}']={k:{**v,'pct_of_accepted_wrong':round(100*v['accepted_wrong']/max(1,total),1)} for k,v in sorted(by.items(),key=lambda kv:-kv[1]['accepted_wrong'])}
    out['hallucination_root_cause_weighted_accepted_wrong']=root
    # hidden dimension scaling
    dims={}
    for suite,(sname,rs) in records.items():
        sp=specs_by[sname]
        for cfg in ['A','D','E']:
            buckets=defaultdict(lambda:{'n':0,'genuine80':0,'strict1000':0,'validated_used':0,'construction':0,'timeouts':0,'accepted_wrong':0})
            for r in rs:
                if r['config']!=cfg or not r['hidden_scope']: continue
                spec=sp[r['id']]; hd=len(spec.get('initial',()))-spec.get('observe_n',0)
                b=buckets[str(hd)]; b['n']+=1; b['genuine80']+=r['genuine_hidden_discovery']; b['strict1000']+=r['strict1000_genuine']; b['validated_used']+=bool(r['validated_latent_discovery'] and r['latent_used']); b['construction']+=r['construction_success']; b['timeouts']+=r['timed_out']; b['accepted_wrong']+=r['open_loop']['accepted_wrong']
            dims[f'{suite}_{cfg}']={k:v for k,v in sorted(buckets.items(),key=lambda kv:int(kv[0]))}
    out['hidden_dim_scaling']=dims
    # horizon/first failure audit (D / A)
    hor={}
    for suite,(sname,rs) in records.items():
        for cfg in ['A','D','E']:
            rr=[r for r in rs if r['config']==cfg]
            first_steps=[]; contam=[]; nfail=0
            for r in rr:
                ff=(r.get('open_loop',{}).get('first_failure') or {})
                if ff.get('step'): first_steps.append(ff['step'])
                if r['open_loop']['wrong']>0: nfail+=1; contam.append(r['open_loop']['wrong'])
            hor[f'{suite}_{cfg}']={"complete80":sum(r['construction_success'] for r in rr),"complete1000":sum(r['open_loop_horizons'].get('1000',{}).get('complete',False) for r in rr),
                "median_first_failure_step":sorted(first_steps)[len(first_steps)//2] if first_steps else None,
                "envs_with_wrong_emissions":nfail,"median_wrong_emissions_given_any":sorted(contam)[len(contam)//2] if contam else None,
                "max_wrong_emissions":max(contam) if contam else 0,"complete10000_test":"not run in Phase25; Spatial IR own synthetic only 4/4 exact+3/3 learned to 10000"}
    out['horizon_audit']=hor
    # environment failure matrix concise (all hidden records for D/E/A) saved separately
    rows=[]
    for suite,(sname,rs) in records.items():
        sp=specs_by[sname]
        for r in rs:
            if r['config'] not in ('A','D','E') or not r['hidden_scope']: continue
            spec=sp[r['id']]; hd=len(spec.get('initial',()))-spec.get('observe_n',0)
            rows.append({'suite':suite,'id':r['id'],'kind':r['kind'],'category':r['category'],'level':r['level'],'hidden_dim':hd,'config':r['config'],
                'need_state_action':r.get('need_state_recognized_action'),'hypotheses_generated':r.get('hypotheses_generated'),
                'attempt_outcomes':r.get('hypothesis_attempt_outcomes'),'discovered_hypothesis':r.get('discovered_hypothesis'),
                'family_match':fam(r.get('discovered_hypothesis')) in expected(r['kind']) if r.get('discovered_hypothesis') else False,
                'validated_latent':r['validated_latent_discovery'],'latent_used':r['latent_used'],'genuine80':r['genuine_hidden_discovery'],
                'strict1000':r['strict1000_genuine'],'construction':r['construction_success'],'timeout':r['timed_out'],'error':r['error'],
                'accepted_wrong':r['open_loop']['accepted_wrong'],'first_failure':(r.get('open_loop',{}).get('first_failure')),'spatial_used':r.get('spatial_model_used')})
    (OUT/'hidden_failure_matrix.json').write_text(json.dumps(rows,indent=1,default=str))
    # ambiguity/control checks
    out['ambiguity_control_checks']={}
    for suite,(sname,rs) in records.items():
        for cfg in 'ABCDEFGHI':
            rr=[r for r in rs if r['config']==cfg]
            amb=[r for r in rr if r.get('ambiguous')]; ctrl=[r for r in rr if r.get('control')]
            out['ambiguity_control_checks'][f'{suite}_{cfg}']={"control_n":len(ctrl),"false_latent_invention":sum(r['false_latent_invention'] for r in ctrl),
                "amb_n":len(amb),"zero_false_safe":sum(r['ambiguous_zero_false_safe'] for r in amb),"whole_refusal":sum(r['correct_refusal_ambiguous'] for r in amb)}
    (OUT/'failure_verification_audit.json').write_text(json.dumps(out,indent=1,default=str))
    print('wrote audit_failures'); print('verification D3',ver['group3_D']); print('root D3',root['group3_D']); print('dims group3_D',dims['group3_D']); print('horizon group3_D',hor['group3_D'])
if __name__=='__main__': main()
