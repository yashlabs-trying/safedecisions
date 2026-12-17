from __future__ import annotations
import argparse, hashlib, json, multiprocessing as mp, sqlite3, time, traceback
from pathlib import Path
from collections import Counter
from phase28.bench import worlds
from phase32.discovery import run_baseline_active, build_pool, rollout_model
from phase33.audit54 import is_equiv
from phase32.oracle import decode
from phase34.elimination import run_selector
BASE=Path('/Users/harshvardhansinghshekhawat/phase34-fixed840-verifier/reports/phase34-fixed840-qualification/raw/fixed840.sqlite3')
HASHES=None; BASELINE=None

def load_base():
    global HASHES, BASELINE
    con=sqlite3.connect(BASE); meta={k:json.loads(v) for k,v in con.execute('SELECT k,v FROM meta')}
    rows=[json.loads(p) for (p,) in con.execute('SELECT payload FROM results')]; con.close()
    p34={r['world_id']:r for r in rows if r['arm']=='P34'}; b32={r['world_id']:r for r in rows if r['arm']=='B32'}; gate={r['world_id']:r for r in rows if r['arm']=='GATE'}
    wlist=[w for s in ('fresh','repeat') for w in worlds.suites()[s]]
    wmap={w['id']:w for w in wlist}
    tapes={wid:worlds.W.tapes(wmap[wid]) for wid in wmap}
    HASHES={'manifest_hash':meta['manifest_hash'],'impl_hash':meta['impl_hash'],'config_hash':meta['config_hash']}
    BASELINE={'wlist':wlist,'wmap':wmap,'tapes':tapes,'p34':p34,'b32':b32,'gate':gate,'meta':meta}
    return BASELINE

def _sha(x): return hashlib.sha256(json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()
def _sim_model(model, tape, h=1000):
    if model is None: return [], 'no_model'
    mem,step=model[0],model[1]; outs=[]; status='completed'; code='rollout_steps_exhausted' if len(tape)>=h else 'tape_end'
    try:
        for i,a in enumerate(tape[:h]):
            z=step(mem,a)
            if z is None: status='STOPPED'; code='step_returned_None'; break
            mem,val=z
            if not isinstance(val,int) or not (0<=val<2**53): status='STOPPED'; code='unsupported_output_value'; break
            outs.append(val)
    except Exception as exc:
        status='STOPPED'; code=f'exception:{type(exc).__name__}'
    return outs, status+':'+code

def _passes80(model, tapes, truth80):
    for tape,yy in zip(tapes,truth80):
        outs,st=_sim_model(model,tape,80)
        if len(outs)<80 or outs[:80]!=yy[:80]: return False
    return True

def _desc_pred(world, desc, tapes, h=1000):
    if desc is None: return None
    if isinstance(desc,list): desc=tuple(desc)
    try: mem,step=decode(desc,world['init'][0])
    except Exception: return None
    out=[]
    for tape in tapes:
        st=mem; o=[]
        for a in tape[:h]:
            z=step(st,a)
            if z is None: break
            st,y=z
            if not isinstance(y,int) or not (0<=y<2**53): break
            o.append(y)
        out.append(o)
    return out

def _traj_analysis(emitted, truth, h=80, stop_status='completed', stop_code='completed'):
    first_wrong=None; first_unanswered=None
    for i in range(min(h,len(emitted))):
        if emitted[i]!=truth[i]:
            first_wrong={'step':i+1,'predicted':emitted[i],'observed':truth[i]}; break
    if len(emitted)<h:
        first_unanswered={'step':len(emitted)+1,'actual_return_status':stop_status,'code_path':stop_code,'predicted':None,'observed':truth[len(emitted)] if len(emitted)<len(truth) else None}
    ev=[x for x in [first_wrong,first_unanswered] if x is not None]
    earliest=min(e['step'] for e in ev) if ev else None
    later_wrong=sum(1 for i in range(earliest or h,min(h,len(emitted))) if emitted[i]!=truth[i]) if earliest else 0
    return {'emitted_steps':len(emitted[:h]),'unanswered_steps':max(0,h-len(emitted[:h])),'first_wrong':first_wrong,'first_unanswered':first_unanswered,
            'earliest_event':earliest,'later_wrong_outputs':later_wrong,'actual_return_status':stop_status,'code_path':stop_code}

def job(wid):
    B=BASELINE; w=B['wmap'][wid]; tapes=B['tapes'][wid]; truth=[worlds.trace(w,t) for t in tapes]; truth80=[y[:80] for y in truth]
    row=B['p34'][wid]; b32row=B['b32'][wid]
    try:
        envA,resA,cpuA=run_baseline_active(w); r=run_selector(w,'repeated',baseline=(envA,resA,cpuA))
        tree=r['tree']; pool=r['pool']; sel=r['selected']; preds=r['preds']; stats=r['stats']; logs=r['logs']
        matches={'selected_descriptor':(json.loads(json.dumps(sel[2])) if sel else None),'trace_hash':stats['trace_hash'],'pool_hash':stats['pool_hash'],'actions':len(tree.edges),
                 'exact80':all(p[:80]==y[:80] for p,y in zip(preds,truth)),'answered80':sum(len(p[:80]) for p in preds),
                 'selected_correct':bool(sel is not None and row.get('selected_correct'))}
        replay_ok=all(matches[k]==({'selected_descriptor':row.get('selected_descriptor'),'trace_hash':row.get('trace_hash'),'pool_hash':row.get('pool_hash'),'actions':row.get('actions'),'exact80':bool(row['metrics']['80']['exact']),'answered80':row['metrics']['80']['answered']}[k]) for k in ['selected_descriptor','trace_hash','pool_hash','actions','exact80','answered80'])
        # per trajectory events
        traj=[]
        if sel is None:
            for ti in range(2):
                emitted=[]; st='UNKNOWN'; code='explicit_refusal_empty_candidate_pool_rollout_returns_empty_prefix'
                a=_traj_analysis(emitted,truth[ti],80,st,code); a.update({'world_id':wid,'tape':ti}); traj.append(a)
            runtime_defect=False
        else:
            for ti,tape in enumerate(tapes):
                emitted,codeinfo=_sim_model(sel,tape,1000)
                # simulate up to80 status/code
                emitted80,statusinfo=_sim_model(sel,tape,80)
                st,code=statusinfo.split(':',1)
                a=_traj_analysis(emitted80,truth[ti],80,st,code); a.update({'world_id':wid,'tape':ti}); traj.append(a)
            runtime_defect=any(t['actual_return_status']=='STOPPED' for t in traj)
        # pool diagnostics
        pool_size=len(pool); any_pass80=False; pass80_models=[]; behavioral='NO'; behavioral_reason='no_candidate_or_no_tape_passing_candidate'
        empty_cause=None; full_stats=None; empty_diag=None
        if pool_size==0:
            _,full_stats=build_pool(tree)
            ps=stats.get('prefix_stats',{})
            init_pool=ps.get('pool_size',stats.get('prefix_pool_size',0))
            trunc=bool(ps.get('truncated') or full_stats.get('truncated'))
            matches_n=sum((full_stats.get('compose_schema_matches') or {}).values())
            old_ret=full_stats.get('old_retained',0)
            if trunc:
                empty_cause='search_truncated_resource_limit'; behavioral='UNRESOLVED'; behavioral_reason='candidate_search_truncated_could_hide_correct_rule'
            elif init_pool and init_pool>0:
                empty_cause='filtering_eliminated_all_candidates_after_evidence'; behavioral='NO'; behavioral_reason='no_candidate_in_final_pool_non_truncated_exhaustive'
            elif matches_n==0 and old_ret==0:
                empty_cause='no_matching_candidate_in_bounded_grammar'; behavioral='NO'; behavioral_reason='bounded_two_component_grammar_plus_original_grammar_zero_survivors_non_truncated'
            else:
                empty_cause='other_empty_pool'; behavioral='UNRESOLVED'; behavioral_reason='pool_empty_with_nonzero_generation_stats_inconsistent'
            empty_diag={'initial_pool_size':init_pool,'final_build_stats':{k:full_stats.get(k) for k in ['old_retained','compose_schema_matches','compose_searched_candidates','compose_truncated','truncated','pool_size','state_pruned']},'matches_sum':matches_n,'old_retained':old_ret,'truncated':trunc}
        else:
            for m,states in pool:
                if _passes80(m,tapes,truth80): pass80_models.append(m)
            any_pass80=len(pass80_models)>0
            # behavioral correctness: any behaviorally correct must pass both80; audit those candidates
            if pass80_models:
                any_unres=False; found=False
                for m in pass80_models:
                    eq,unres=is_equiv(w,m[2],truth,tapes)
                    if eq: found=True; break
                    if unres: any_unres=True
                if found: behavioral='YES'; behavioral_reason='independent_equivalence_proved_correct_candidate_in_pool'
                elif any_unres: behavioral='UNRESOLVED'; behavioral_reason='pass80_candidate_equivalence_audit_capped'
                else: behavioral='NO'; behavioral_reason='pass80_candidates_all_failed_equivalence_non_truncated'
            else:
                trunc=bool(stats.get('prefix_stats',{}).get('truncated'))
                behavioral='UNRESOLVED' if trunc else 'NO'
                behavioral_reason='search_truncated_no_pass80_candidate' if trunc else 'no_pool_candidate_passes_both80_tapes'
        # concrete B32 fallback prediction if P34 pool empty
        fallback=None
        if pool_size==0:
            desc=b32row.get('selected_descriptor')
            fp=_desc_pred(w,desc,tapes,80)
            if fp is not None:
                ans=sum(len(p[:80]) for p in fp); wr=sum(a!=b for p,y in zip(fp,truth80) for a,b in zip(p[:80],y)); ex=all(p[:80]==y[:80] for p,y in zip(fp,truth80))
                fallback={'source':'Phase32 B selected_descriptor','available':True,'answered80':ans,'wrong80':wr,'exact80':bool(ex),'error_pct':round(100*wr/ans,4) if ans else None}
            else: fallback={'source':'Phase32 B selected_descriptor','available':False,'answered80':0,'wrong80':0,'exact80':False,'error_pct':None}
        # logging caps from replay logs
        bfs_caps=sum((x.get('search') or {}).get('bfs_capped',0) for x in logs); bfs_to=sum((x.get('search') or {}).get('bfs_timeouts',0) for x in logs)
        payload={'world_id':wid,'family':w['family'],'suite':row.get('subset'),'replay_matches_baseline':bool(replay_ok),'replay_mismatch_details':{k:matches[k] for k in matches},
                 'pool_size':pool_size,'selected_descriptor':sel[2] if sel else None,'selected_correct_from_db':bool(row.get('selected_correct')),'exact80':bool(row['metrics']['80']['exact']),'metrics80':row['metrics']['80'],'metrics1000':row['metrics']['1000'],
                 'candidate_pool_empty':pool_size==0,'empty_pool_cause':empty_cause,'empty_diag':empty_diag,'any_candidate_passes_both80':any_pass80,'n_candidates_passing_both80':len(pass80_models),
                 'behaviorally_correct_candidate_available':behavioral,'behavioral_reason':behavioral_reason,'selection_opportunity':bool(pool_size>0 and any_pass80 and not row['metrics']['80']['exact']),
                 'runtime_defect_caused_stop':runtime_defect,'actions':len(tree.edges),'stats_selected':{k:v for k,v in stats.items() if k in ['probe_actions','baseline_continuation_actions','experiments_executed','trigger_rounds','refit_final','pool_size','prefix_pool_size']},
                 'prefix_stats_summary':{k:v for k,v in (stats.get('prefix_stats') or {}).items() if k in ['pool_size','old_retained','compose_searched_candidates','compose_truncated','truncated','compose_schema_matches','state_pruned']},
                 'logs_summary':{'events':len(logs),'live_experiments':sum(1 for x in logs if x.get('kind')=='live_experiment'),'baseline_continuations':sum(1 for x in logs if x.get('kind')=='baseline_continuation'),'fallbacks':sum(1 for x in logs if x.get('kind')=='fallback'),'pool_after_trace':[x.get('pool_after') for x in logs if 'pool_after' in x],'bfs_caps':bfs_caps,'bfs_timeouts':bfs_to},
                 'b32_fallback':fallback,'trajectory_totals':{'requested80':160,'answered80':sum(t['emitted_steps'] for t in traj),'unanswered80':sum(t['unanswered_steps'] for t in traj),'wrong80':sum(1 for ti,t in enumerate(traj) for i in range(min(80,len(preds[ti]))) if preds[ti][i]!=truth[ti][i])}}
        return wid,payload,traj,None
    except Exception as exc:
        return wid,None,None,{'world_id':wid,'error':f'{type(exc).__name__}:{exc}','trace':traceback.format_exc()[-1500:]}

def _init_db(path):
    con=sqlite3.connect(path,timeout=60); con.execute('PRAGMA journal_mode=WAL'); con.execute('PRAGMA synchronous=FULL')
    con.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS worlds(world_id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS trajectories(world_id TEXT,tape INTEGER,payload TEXT NOT NULL,PRIMARY KEY(world_id,tape))')
    con.execute('CREATE TABLE IF NOT EXISTS failures(id INTEGER PRIMARY KEY AUTOINCREMENT,world_id TEXT,error TEXT,trace TEXT,ts REAL)')
    con.commit(); return con

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--jobs',type=int,default=4); ap.add_argument('--limit',type=int); ap.add_argument('--kill-after',type=int)
    args=ap.parse_args(); B=load_base(); H=HASHES; failed=[wid for wid,r in B['p34'].items() if not r['metrics']['80']['exact']]
    failed.sort(key=lambda wid:[w['id'] for w in B['wlist']].index(wid)); failed=failed[:args.limit] if args.limit else failed
    args.out.mkdir(parents=True,exist_ok=True); dbp=args.out/'audit.sqlite3'; con=_init_db(dbp)
    for k,v in [('baseline_hashes',H),('failed_ids',failed)]: con.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(k,json.dumps(v,sort_keys=True)))
    existing={wid for (wid,) in con.execute('SELECT world_id FROM worlds')}
    # only reuse if trajectory rows complete
    complete=set()
    for wid in existing:
        t=con.execute('SELECT COUNT(*) FROM trajectories WHERE world_id=?',(wid,)).fetchone()[0]
        if t==2: complete.add(wid)
    pending=[wid for wid in failed if wid not in complete]; print('failed',len(failed),'complete',len(complete),'pending',len(pending),flush=True)
    t0=time.time(); done_rows=0
    if pending:
        with mp.get_context('fork').Pool(args.jobs,maxtasksperchild=8) as pool:
            for wid,payload,traj,err in pool.imap_unordered(job,pending,chunksize=1):
                if err:
                    con.execute('INSERT INTO failures(world_id,error,trace,ts) VALUES(?,?,?,?)',(err['world_id'],err['error'],err.get('trace',''),time.time())); con.commit(); continue
                con.execute('INSERT OR REPLACE INTO worlds VALUES(?,?)',(wid,json.dumps(payload,default=str)))
                for tr in traj: con.execute('INSERT OR REPLACE INTO trajectories VALUES(?,?,?)',(wid,tr['tape'],json.dumps(tr,default=str)))
                con.commit(); done_rows+=1
                if done_rows%10==0: print('audited',done_rows,'/',len(pending),'elapsed',round(time.time()-t0,1),flush=True)
                if args.kill_after and done_rows>=args.kill_after:
                    pool.terminate(); pool.join(); print('KILLED_AFTER',done_rows,flush=True); break
    con.close(); print('DONE',len(complete)+done_rows,'elapsed',round(time.time()-t0,1))
if __name__=='__main__': main()
