from __future__ import annotations
import json, sqlite3, sys
from pathlib import Path
from collections import Counter, defaultdict
BASE=Path('/Users/harshvardhansinghshekhawat/phase34-fixed840-verifier/reports/phase34-fixed840-qualification/raw/fixed840.sqlite3')
AUD=Path('reports/phase35-coverage-failure-audit/raw/audit/audit.sqlite3')
def load():
    b=sqlite3.connect(BASE); meta={k:json.loads(v) for k,v in b.execute('SELECT k,v FROM meta')}
    rows=[json.loads(p) for (p,) in b.execute('SELECT payload FROM results')]; b.close()
    a=sqlite3.connect(AUD); worlds=[json.loads(p) for (p,) in a.execute('SELECT payload FROM worlds')]
    trajs=[json.loads(p) for (_,p) in a.execute('SELECT world_id,payload FROM trajectories')]
    fails=a.execute('SELECT COUNT(*) FROM failures').fetchone()[0]; a.close()
    return meta,rows,worlds,trajs,fails
def main():
    meta,rows,worlds,trajs,fails=load()
    p34={r['world_id']:r for r in rows if r['arm']=='P34'}; b32={r['world_id']:r for r in rows if r['arm']=='B32'}; gate={r['world_id']:r for r in rows if r['arm']=='GATE'}
    exact80=sum(r['metrics']['80']['exact'] for r in p34.values()); exact1000=sum(r['metrics']['1000']['exact'] for r in p34.values())
    ans=sum(r['metrics']['80']['answered'] for r in p34.values()); wrong=sum(r['metrics']['80']['wrong'] for r in p34.values())
    selected_correct=sum(r.get('selected_correct',False) for r in p34.values()); no_cand=sum(r['pool_size']==0 for r in p34.values())
    requested=840*160; unanswered=requested-ans; target85=114240; gap85=target85-ans
    base={'n_worlds':len(p34),'requested80':requested,'answered80':ans,'wrong80':wrong,'unanswered80':unanswered,'coverage_pct':round(100*ans/requested,4),'error_pct_answered':round(100*wrong/ans,4),
          'exact80':exact80,'failed80':840-exact80,'exact1000':exact1000,'selected_correct':selected_correct,'no_candidate_worlds':no_cand,'target85_answers':target85,'gap_to_85_answers':gap85,
          'needed_worlds_full160':gap85/160,'db_hashes':{k:meta[k] for k in ['manifest_hash','impl_hash','config_hash']},'failure_records_retry_history':fails}
    # world accounting
    cats=Counter(); empty_causes=Counter(); behavior=Counter(); runtime_defects=0; selection_opp=0; replay_bad=[]; any_pass=0; no_pass_ans=0
    cause_steps=defaultdict(int); cause_worlds=Counter(); cause_b32=defaultdict(lambda:{'worlds':0,'avail_worlds':0,'answered':0,'wrong':0,'exact80':0})
    beh_by_pool=Counter(); shell=[]
    for w in worlds:
        wid=w['world_id']; ok=w['replay_matches_baseline']
        if not ok: replay_bad.append(wid)
        pass80=w['any_candidate_passes_both80']; any_pass+=int(pass80)
        behavior[w['behaviorally_correct_candidate_available']]+=1
        beh_by_pool[(w['candidate_pool_empty'],w['behaviorally_correct_candidate_available'])]+=1
        if w['runtime_defect_caused_stop']: runtime_defects+=1
        if w['selection_opportunity']: selection_opp+=1
        unans=w['trajectory_totals']['unanswered80']
        if w['candidate_pool_empty']:
            cause=w['empty_pool_cause'] or 'UNKNOWN_EMPTY_CAUSE'
            cat='empty_pool__'+cause
            empty_causes[cause]+=1
        elif pass80:
            cat='nonempty_pool_selection_opportunity_candidate_passes_both80'
        else:
            cat='nonempty_pool_no_candidate_passes_both80'
        cats[cat]+=1; cause_steps[cat]+=unans; cause_worlds[cat]+=1
        if w['candidate_pool_empty']:
            fb=w['b32_fallback']; d=cause_b32[cat]; d['worlds']+=1
            if fb.get('available'): d['avail_worlds']+=1; d['answered']+=fb['answered80']; d['wrong']+=fb['wrong80']; d['exact80']+=int(fb['exact80'])
    traj_summary={'n_trajectories':len(trajs),'requested_steps':307*160,'emitted_steps':sum(t['emitted_steps'] for t in trajs),'unanswered_steps':sum(t['unanswered_steps'] for t in trajs),
                  'traj_with_first_wrong':sum(t['first_wrong'] is not None for t in trajs),'traj_with_first_unanswered':sum(t['first_unanswered'] is not None for t in trajs),
                  'first_unanswered_step_counts':dict(Counter(t['first_unanswered']['step'] for t in trajs if t['first_unanswered'])),
                  'actual_return_status_counts':dict(Counter(t['actual_return_status'] for t in trajs)),
                  'code_path_counts':dict(Counter(t['code_path'] for t in trajs)),
                  'earliest_event_step_counts_top':dict(Counter(t['earliest_event'] for t in trajs).most_common(10)),
                  'later_wrong_outputs_total':sum(t['later_wrong_outputs'] for t in trajs)}
    # coverage group ranking
    ranks=sorted([{'cause':c,'worlds':cause_worlds[c],'unanswered_steps':cause_steps[c],'needed_if_all_recovered':0,'b32_fallback':dict(cause_b32[c])} for c in cause_worlds],key=lambda x:(-x['unanswered_steps'],-x['worlds']))
    # cumulative coverage needed
    rem=gap85; acc=0
    for r in ranks:
        take=min(rem,r['unanswered_steps']); acc+=take; rem-=take; r['needed_from_group_for_85']=take
    # fallback combined
    fb_answered=sum(d['answered'] for d in cause_b32.values()); fb_wrong=sum(d['wrong'] for d in cause_b32.values()); fb_exact=sum(d['exact80'] for d in cause_b32.values())
    fallback_combined={'fallback_available_worlds':sum(d['avail_worlds'] for d in cause_b32.values()),'additional_answered80':fb_answered,'additional_wrong80':fb_wrong,
                       'combined_answered80':ans+fb_answered,'combined_coverage_pct':round(100*(ans+fb_answered)/requested,4),'combined_wrong80':wrong+fb_wrong,
                       'combined_error_pct':round(100*(wrong+fb_wrong)/(ans+fb_answered),4) if ans+fb_answered else None,'combined_exact80':exact80+fb_exact,
                       'meets85_and_2pct':bool((ans+fb_answered)/requested>=0.85 and (wrong+fb_wrong)/(ans+fb_answered)<0.02) if ans+fb_answered else False}
    # regressions
    p33=json.loads(Path('/Users/harshvardhansinghshekhawat/phase34-fixed840-verifier/reports/phase34-fixed840-qualification/analysis.json').read_text())
    regids=[x['world_id'] for x in p33['P34_vs_B32_80']['regressions']]; p33reg={x['world_id']:x for x in p33['P34_vs_B32_80']['regressions']}
    wmap={w['world_id']:w for w in worlds}
    regs=[]
    for wid in regids:
        w=wmap.get(wid)
        if w: regs.append({'world_id':wid,'family':w['family'],'empty':w['candidate_pool_empty'],'empty_cause':w['empty_pool_cause'],'any_pass80':w['any_candidate_passes_both80'],'behavioral':w['behaviorally_correct_candidate_available'],'runtime_defect':w['runtime_defect_caused_stop'],'first_bad':p33reg.get(wid,{}).get('P34_first_bad'),'correct_candidate_available_phase34':p33reg.get(wid,{}).get('correct_candidate_available')})
    perfect={'baseline_exact80':exact80,'failed_worlds_with_existing_candidate_passing_both80':any_pass,'perfect_selection_exact80_ceiling':exact80+any_pass,'gain_over_533':any_pass,'reaches_630':bool(exact80+any_pass>=630),'unresolved_worlds':len(replay_bad),'note':'Exhaustive test of every frozen final-pool candidate on both80 tapes; no cap; selected candidate failed in all307; no lower/upper bound gap'}
    out={'schema':'phase35_analysis_v1','baseline_recount':base,'world_accounting':dict(cats),'empty_pool_causes':dict(empty_causes),'behavioral_correct_availability':dict(behavior),'behavioral_by_pool':{str(k):v for k,v in beh_by_pool.items()},
         'runtime_defect_worlds':runtime_defects,'selection_opportunity_worlds':selection_opp,'unresolved_replay_ids':replay_bad,'trajectory_accounting':traj_summary,'cause_ranking':ranks,
         'concrete_fallback_B32':fallback_combined,'perfect_selection':perfect,'regressions_12':regs,
         'world_behavior_counts':{'had_existing_candidate_pass_both80':any_pass,'no_such_candidate':len(worlds)-any_pass-len(replay_bad),'unresolved':len(replay_bad)}}
    Path('reports/phase35-coverage-failure-audit/analysis.json').write_text(json.dumps(out,indent=1,default=str))
    print(json.dumps(out['world_behavior_counts']),json.dumps(out['world_accounting']),json.dumps(out['empty_pool_causes']))
    print('behavior',out['behavioral_correct_availability']); print('perfect',perfect); print('fallback',fallback_combined); print('ranks')
    for r in ranks: print(r)
    print('traj',traj_summary); print('regs',len(regs),Counter((r['empty'],r['any_pass80'],r['behavioral']) for r in regs))
if __name__=='__main__': main()
