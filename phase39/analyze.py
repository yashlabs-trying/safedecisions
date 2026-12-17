from __future__ import annotations
import csv,json,math,statistics,sqlite3,random,os
from pathlib import Path
from collections import Counter,defaultdict
BASE=Path('reports/autumnbench-full-audit'); DB=BASE/'raw/full_public_v2/run.sqlite3'
def pct(vals,p):
 v=sorted(vals); return v[min(len(v)-1,max(0,math.ceil(p*len(v))-1))]
def main():
 con=sqlite3.connect(DB); meta={k:json.loads(v) for k,v in con.execute('select k,v from meta')}
 rows=[json.loads(p) for (p,) in con.execute('select payload from tasks')]; con.close()
 # task matrix
 matrix=[]
 for r in rows:
  o=r.get('outcome') or {}; pr_path=Path(r['task_dir'])/'prediction_record.json'; pr=json.loads(pr_path.read_text()) if pr_path.exists() else {}
  ev_path=Path(r['task_dir'])/'adapter_events.jsonl'; ev=[json.loads(l) for l in ev_path.read_text().splitlines()] if ev_path.exists() else []
  first=ev[0]['epoch'] if ev else None; last=ev[-1]['epoch'] if ev else None; reset=next((e['epoch'] for e in ev if e['event']=='agent_reset'),first)
  inter=[e for e in ev if e['event']=='interactive_action']; last_int=inter[-1]['epoch'] if inter else reset
  fam=r['family']; outcome=r['category']; reward=r['reward']
  if fam=='masked_frame_prediction':
   if outcome=='unknown_no_submission':
    cc=pr.get('candidate_count'); surv=pr.get('survivors'); reason=o.get('reason'); pred_reason=pr.get('prediction',{}).get('reason')
    if cc==0: first_ev='candidate_fit_produced_empty_list'; cause='grid learner candidate grammar produced zero movement/click candidates on exploration evidence'; conf='medium-high'
    elif surv==0: first_ev=f'exploration_fit_eliminated_all_{cc}'; cause='all capped/generated movement+click rules contradicted by exploration transitions (multi-object/static or complex dynamics; pilot replay supports static-object shift mismatch)'; conf='medium (exact evidence index not instrumented per task)'
    elif pred_reason=='multiple_candidates_or_choices': first_ev='final_choice_disagreement'; cause='surviving candidates predict multiple choices'; conf='high'
    else: first_ev='final_unmasked_cell_filter'; cause='surviving candidates failed unmasked final cells'; conf='high'
   else:
    first_ev='submitted_identity_rule'; cause='two zero-movement/identity-ish candidates matched exploration and selected wrong choice (copy/last-visible control fails; no dynamics learned)'; conf='high'
  elif fam=='planning':
   first_ev='planning_test_phase_reached'; cause='no learned planning solver; minimal legal noop+quit policy yields official zero'; conf='high'
  else:
   first_ev='change_detection_test_phase_reached'; cause='no learned CD solver; naive wait3+I found change+choose_frame_0+Submit scored -1'; conf='high'
  startup=round(r['wall_s']-(last-first),4) if first and last else None
  exploration=round(last_int-reset,4) if reset and last_int else None
  test_inf=round(last-last_int,4) if last and last_int else None
  matrix.append({'task_id':r['task_id'],'program':r['program'],'world':r['program'],'family':fam,'manifest_index':r['manifest_index'],'outcome':outcome,'reward':reward,'scored':r['scored'],'official_reward_csv':r.get('official_reward_csv'),
   'submission':o.get('submission'),'reason':o.get('reason'),'family_gap':o.get('family_gap'),'first_decisive_event':first_ev,'primary_cause':cause,'confidence':conf,
   'mfp_candidates':pr.get('candidate_count'),'mfp_survivors':pr.get('survivors'),'mfp_eliminations':pr.get('eliminations'),'mfp_prediction_status':pr.get('prediction',{}).get('status'),'mfp_prediction_reason':pr.get('prediction',{}).get('reason'),
   'wall_s':r['wall_s'],'cpu_s':r['cpu_s'],'peak_rss_bytes_macos':r['peak_rss_kb'],'startup_s':startup,'exploration_s':exploration,'test_inference_s':test_inf,'trace_dir':r['task_dir']})
 # scores
 fams=sorted({r['family'] for r in rows}); byfam={}
 for f in fams:
  rr=[r for r in rows if r['family']==f]; cat=Counter(r['category'] for r in rr); raw=sum((r['reward'] or 0) for r in rr); clipped=sum(max(0.0,r['reward'] or 0) if r['scored'] else 0.0 for r in rr)
  byfam[f]={'n':len(rr),'categories':dict(cat),'raw_points':raw,'raw_mean_pct':round(100*raw/len(rr),4),'clipped_points':clipped,'clipped_mean_pct':round(100*clipped/len(rr),4),'submitted':sum(1 for r in rr if (r.get('outcome') or {}).get('status')=='submitted'),'scored':sum(r['scored'] for r in rr),'unknown':sum(r['category']=='unknown_no_submission' for r in rr),'wall_med_s':round(statistics.median([r['wall_s'] for r in rr]),4),'wall_p95_s':round(pct([r['wall_s'] for r in rr],.95),4),'wall_max_s':round(max(r['wall_s'] for r in rr),4)}
 raw_total=sum((r['reward'] or 0) for r in rows); clipped_total=sum(max(0.0,r['reward'] or 0) if r['scored'] else 0.0 for r in rows)
 scored_rows=[r for r in rows if r['scored']]
 overall={'available_tasks':60,'expected_full_tasks':129,'unavailable_not_public':69,'categories':dict(Counter(r['category'] for r in rows)),'submitted':sum(1 for r in rows if (r.get('outcome') or {}).get('status')=='submitted'),'scored':sum(r['scored'] for r in rows),'unknown':sum(r['category']=='unknown_no_submission' for r in rows),
  'raw_points':raw_total,'raw_mean_pct':round(100*raw_total/60,4),'clipped_points':clipped_total,'clipped_mean_pct':round(100*clipped_total/60,4),'conditional_mean_over_scored_pct':round(100*sum((r['reward'] or 0) for r in scored_rows)/len(scored_rows),4) if scored_rows else None,
  'target50_public_points':30.0,'gap_raw_points':round(30.0-raw_total,2),'gap_clipped_points':round(30.0-clipped_total,2),
  'equal_weight_family_mean_raw_pct':round(sum(v['raw_mean_pct'] for v in byfam.values())/len(byfam),4),'equal_weight_family_mean_clipped_pct':round(sum(v['clipped_mean_pct'] for v in byfam.values())/len(byfam),4),
  'mfp_candidate_breakdown':{str(k):v for k,v in Counter((r['mfp_candidates'],r['mfp_survivors'],r['mfp_prediction_reason'] or r['outcome']) for r in matrix if r['family']=='masked_frame_prediction').items()},
  'world_count':len({r['program'] for r in rows}),'pilot_exposure':{'task_id':'2ARJ7','outcome':next(x['outcome'] for x in matrix if x['task_id']=='2ARJ7'),'reward':next(x['reward'] for x in matrix if x['task_id']=='2ARJ7'),'excluded_aggregate':{'n':59,'raw_points':raw_total,'raw_mean_pct':round(100*raw_total/59,4),'clipped_mean_pct':0.0,'submitted':sum(1 for r in rows if r['task_id']!='2ARJ7' and (r.get('outcome') or {}).get('status')=='submitted'),'scored':sum(1 for r in rows if r['task_id']!='2ARJ7' and r['scored'])}}}
 # world bootstrap
 byworld=defaultdict(list)
 for r in rows: byworld[r['program']].append(r)
 raw_world=[sum((r['reward'] or 0) for r in v)/len(v) for v in byworld.values()]
 clip_world=[sum(max(0.0,r['reward'] or 0) if r['scored'] else 0.0 for r in v)/len(v) for v in byworld.values()]
 def boot(vals):
  rng=random.Random(3939); b=[]
  for _ in range(4000):
   s=0
   for _ in range(len(vals)): s+=vals[rng.randrange(len(vals))]
   b.append(s/len(vals))
  b.sort(); return {'worlds':len(vals),'mean':round(sum(vals)/len(vals),4),'ci95':[round(b[int(.025*len(b))],4),round(b[int(.975*len(b))-1],4)]}
 overall['world_bootstrap_raw_reward']=boot(raw_world); overall['world_bootstrap_clipped_reward']=boot(clip_world)
 # timings
 all_w=[r['wall_s'] for r in rows]; all_c=[r['cpu_s'] for r in rows]; rss=max(r['peak_rss_kb'] for r in rows)
 startup=[r['startup_s'] for r in matrix if r['startup_s'] is not None]; explore=[r['exploration_s'] for r in matrix if r['exploration_s'] is not None]; test=[r['test_inference_s'] for r in matrix if r['test_inference_s'] is not None]
 timing={'total_task_wall_s':round(sum(all_w),3),'total_task_cpu_s':round(sum(all_c),3),'peak_child_rss_bytes_macos':rss,'peak_child_rss_mib':round(rss/1024/1024,2),'wall_median_s':round(statistics.median(all_w),4),'wall_p95_s':round(pct(all_w,.95),4),'wall_max_s':round(max(all_w),4),
  'cpu_median_s':round(statistics.median(all_c),4),'cpu_p95_s':round(pct(all_c,.95),4),'cpu_max_s':round(max(all_c),4),
  'stage_proxies_s':{'runner_startup_env_init_total':round(sum(startup),3),'runner_startup_env_init_median':round(statistics.median(startup),4),'exploration_protocol_total':round(sum(explore),3),'exploration_protocol_median':round(statistics.median(explore),4),'test_inference_submission_total':round(sum(test),3),'test_inference_submission_median':round(statistics.median(test),4)},
  'timing_by_outcome':{},'note':'Stage proxies from adapter event epochs: startup=wall-(last_event-agent_initialize) includes Hydra/protobuf/env init and process teardown; exploration=reset→last interactive_action includes env stepping+grid decoding; test_inference=last_interactive→final event includes MFP frame playback+candidate fit/filter/prediction and planning/CD protocol submission. Internal decoding vs stepping and candidate generation vs filtering are not separately instrumented in frozen adapter; logging/serialization is embedded and runner DB write total <0.2s. Peak RSS is macOS ru_maxrss bytes (~150MB child max).'}
 for outcome in sorted({r['category'] for r in rows}):
  rr=[r for r in rows if r['category']==outcome]
  timing['timing_by_outcome'][outcome]={'n':len(rr),'wall_med_s':round(statistics.median([r['wall_s'] for r in rr]),4),'wall_p95_s':round(pct([r['wall_s'] for r in rr],.95),4),'cpu_med_s':round(statistics.median([r['cpu_s'] for r in rr]),4)}
 out={'schema':'phase39_full_public_audit_analysis_v1','meta':meta,'overall':overall,'by_family':byfam,'timing':timing,'task_matrix':matrix,
  'unavailable_full_suite':{'expected':129,'available_public_manifest':60,'unavailable':69,'reason':'pinned official public dataset manifest_public.json total_count=60; other manifest files manifest.json/manifest_full.json return403 Permission denied; cannot legally access hidden tasks/programs/answers','consequence':'Full 129-task official score, 50% full target (64.5 points), and remaining69 rows are undetermined/unavailable; all reported scores are on the complete public60 (20 worlds×3 families).'}}
 BASE.mkdir(parents=True,exist_ok=True); (BASE/'analysis.json').write_text(json.dumps(out,indent=1,default=str))
 # failure matrix csv
 keys=['task_id','program','family','manifest_index','outcome','reward','scored','submission','reason','family_gap','first_decisive_event','primary_cause','confidence','mfp_candidates','mfp_survivors','mfp_eliminations','mfp_prediction_status','mfp_prediction_reason','wall_s','cpu_s','startup_s','exploration_s','test_inference_s','trace_dir']
 with (BASE/'failure_matrix.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=keys); w.writeheader()
  for r in matrix: w.writerow({k:r.get(k) for k in keys})
 print(json.dumps({'overall':overall,'by_family':byfam,'timing':timing},indent=1,default=str))
if __name__=='__main__': main()
