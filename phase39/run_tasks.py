from __future__ import annotations
import argparse, hashlib, json, os, resource, sqlite3, subprocess, sys, time, traceback
from pathlib import Path
BENCH=Path('/Users/harshvardhansinghshekhawat/autumnbench-pilot'); DATA=BENCH/'python_examples/autumnbench/example_benchmark'
PY=Path('/Users/harshvardhansinghshekhawat/autumnbench-pilot/venv/bin/python')
WORK=Path('/Users/harshvardhansinghshekhawat/autumnbench-audit-verifier')
MANIFEST=DATA/'manifest_public.json'
OFFICIAL_COMMIT='d0d4e9251151778415cc5195c5dfb8296a5ded24'; PHASE37_COMMIT='f41ff6a'
def sha(x): return hashlib.sha256(x if isinstance(x,bytes) else json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()
def load_manifest():
    m=json.loads(MANIFEST.read_text()); tasks=[]
    for i,f in enumerate(m['files']):
        tasks.append({'manifest_index':i,'task_id':f['id'],'program':f['program'],'family':f['type']})
    assert len(tasks)==60 and len({t['task_id'] for t in tasks})==60
    return tasks,m
def impl_hashes():
    files=['phase39/full_adapter.py','phase39/run_tasks.py','phase37/grid.py','phase37/learner.py','phase37/autumn_adapter.py']
    return {f:sha((WORK/f).read_bytes()) for f in files}
def config():
    return {'official_repo':'BasisResearch/MARAProtocol','official_commit':OFFICIAL_COMMIT,'official_runner':'python -m python_examples.autumnbench.run_no_server','phase37_frozen_commit':PHASE37_COMMIT,'phase38_diagnostic_rule':'excluded from scored agent','public_manifest_total':60,'official_full_suite_expected':129,'trials':1,'max_interaction_steps':200,'max_steps_controller':501,'render_mode':'text','seed':0,'stack_frames':'official default true','per_task_timeout_s':120,'cpu_only':True,'llm_calls':0,'adapter_policy':'automatic Phase37 GridLearner for MFP; minimal protocol-compliant planning noop+quit and CD noop*3+I found change+choose_frame_0+Submit choice; capability gaps recorded','official_published_config_note':'matches conf full_evaluation max_interaction_steps200/stack_frames true/seed0 except no LLM/scratchpad and per-task isolated official runner invocation'}
def _init(db):
    con=sqlite3.connect(db,timeout=60); con.execute('PRAGMA journal_mode=WAL'); con.execute('PRAGMA synchronous=FULL')
    con.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS tasks(task_id TEXT,trial INTEGER,manifest_index INTEGER,program TEXT,family TEXT,manifest_hash TEXT,impl_hash TEXT,config_hash TEXT,status TEXT,category TEXT,reward REAL,scored INTEGER,payload TEXT,PRIMARY KEY(task_id,trial))')
    con.execute('CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY AUTOINCREMENT,task_id TEXT,trial INTEGER,attempt INTEGER,rc INTEGER,timed_out INTEGER,error TEXT,wall_s REAL,cpu_s REAL,peak_rss_kb INTEGER,ts REAL)')
    con.commit(); return con
def classify(rc,timed_out,outcome,reward,results_exists):
    if timed_out: return 'timeout',False,None
    if outcome is None and not results_exists: return ('crash' if rc!=0 else 'infrastructure_failure'),False,None
    if outcome is not None and outcome.get('status')=='UNKNOWN': return 'unknown_no_submission',False,None
    if outcome is not None and outcome.get('status')=='submitted':
        if reward is None: return 'submitted_but_no_score',False,None
        if reward>=0.999: return 'full_credit',True,reward
        if reward>0: return 'partial_credit',True,reward
        if reward==0: return 'submitted_zero',True,reward
        return 'submitted_negative',True,reward
    if reward is not None:
        if reward>=0.999: return 'full_credit',True,reward
        if reward>0: return 'partial_credit',True,reward
        if reward==0: return 'submitted_zero',True,reward
        return 'submitted_negative',True,reward
    return 'unsupported_interface',False,None
def run_one(task,trial,outdir,manifest_hash,ih,ch,timeout):
    outdir=Path(outdir).resolve(); tdir=(outdir/f"task_{task['task_id']}_{task['family']}_t{trial}").resolve(); tdir.mkdir(parents=True,exist_ok=True); (tdir/'logs').mkdir(exist_ok=True)
    launch=time.time(); env=os.environ.copy(); env.update({'PHASE39_TASK_DIR':str(tdir),'AUTUMN_TASK_START_EPOCH':str(launch),'PYTHONPATH':f"{WORK}:{BENCH}"})
    cmd=[str(PY),'-m','python_examples.autumnbench.run_no_server','agent=autumn_full_audit_adapter',f"envs=[{task['program']}]",f"task_name={task['family'].replace('masked_frame_prediction','mfp').replace('change_detection','cd')}",f"data_dir={DATA}",f"output_csv={(tdir/'results.csv').resolve()}",f"logging_path={(tdir/'logs').resolve()}",'max_interaction_steps=200','render_mode=text','seed=0',f'hydra.run.dir={(tdir/"hydra_run").resolve()}']
    before_cpu=resource.getrusage(resource.RUSAGE_CHILDREN); rc=None; timed=False; err=None; stdout=stderr=''
    try:
        proc=subprocess.run(cmd,cwd=str(BENCH),env=env,capture_output=True,text=True,timeout=timeout)
        rc=proc.returncode; stdout=proc.stdout; stderr=proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed=True; rc=None; stdout=(exc.stdout or '') if isinstance(exc.stdout,str) else ''; stderr=(exc.stderr or '') if isinstance(exc.stderr,str) else ''; err='timeout'
    except Exception as exc:
        rc=-1; err=f'{type(exc).__name__}:{exc}'
    end=time.time(); after_cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
    (tdir/'task_stdout.log').write_text(stdout or ''); (tdir/'task_stderr.log').write_text(stderr or '')
    cpu=(after_cpu.ru_utime-before_cpu.ru_utime)+(after_cpu.ru_stime-before_cpu.ru_stime)
    peak=after_cpu.ru_maxrss
    outcome=None
    if (tdir/'adapter_outcome.json').exists():
        try: outcome=json.loads((tdir/'adapter_outcome.json').read_text())
        except Exception: outcome=None
    reward=None; results_exists=(tdir/'results.csv').exists()
    if results_exists:
        try:
            lines=(tdir/'results.csv').read_text().strip().splitlines()
            if len(lines)>=2:
                # Environment,Reward,...
                parts=lines[1].split(','); reward=float(parts[1])
        except Exception: reward=None
    events=[]
    if (tdir/'adapter_events.jsonl').exists():
        for l in (tdir/'adapter_events.jsonl').read_text().splitlines():
            try: events.append(json.loads(l))
            except Exception: pass
    cat,scored,reward_val=classify(rc,timed,outcome,reward,results_exists)
    payload={'task_id':task['task_id'],'program':task['program'],'family':task['family'],'manifest_index':task['manifest_index'],'trial':trial,'manifest_hash':manifest_hash,'impl_hash':ih,'config_hash':ch,
             'status':'completed' if not (cat in ('timeout','crash','infrastructure_failure')) else cat,'category':cat,'reward':reward_val,'scored':bool(scored),'official_reward_csv':reward,'rc':rc,'timed_out':timed,'error':err,
             'wall_s':round(end-launch,4),'cpu_s':round(cpu,4),'peak_rss_kb':int(peak),'outcome':outcome,'adapter_event_count':len(events),'events_epochs':[{'event':e.get('event'),'epoch':e.get('epoch')} for e in events],'task_dir':str(tdir),'cmd':cmd}
    return payload,{'task_id':task['task_id'],'trial':trial,'attempt':0,'rc':rc,'timed_out':timed,'error':err,'wall_s':payload['wall_s'],'cpu_s':payload['cpu_s'],'peak_rss_kb':peak}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--timeout',type=float,default=120.0); ap.add_argument('--limit',type=int); ap.add_argument('--only',default=''); args=ap.parse_args()
    out=args.out.resolve(); out.mkdir(parents=True,exist_ok=True); db=out/'run.sqlite3'; con=_init(db); tasks,man=load_manifest(); mh=sha(man); ih=impl_hashes(); ihh=sha(ih); cfg=config(); ch=sha(cfg)
    for k,v in [('manifest_hash',mh),('impl_hash',ihh),('impl_hashes',ih),('config_hash',ch),('config',cfg),('available_tasks',60),('expected_full_tasks',129),('unavailable_tasks_not_public',69),('official_commit',OFFICIAL_COMMIT),('manifest_source',str(MANIFEST))]: con.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(k,json.dumps(v,sort_keys=True)))
    con.commit()
    valid={(tid,tr) for tid,tr,m,im,cf,status in con.execute('SELECT task_id,trial,manifest_hash,impl_hash,config_hash,status FROM tasks') if m==mh and im==ihh and cf==ch and status not in ('timeout','crash','infrastructure_failure')}
    pending=[]; only=set(args.only.split(',')) if args.only else None
    for t in tasks:
        if (t['task_id'],0) in valid: continue
        if only and t['task_id'] not in only: continue
        pending.append(t)
    if args.limit: pending=pending[:args.limit]
    print('DB',db,'available_tasks',len(tasks),'expected_full',129,'completed_valid',len(valid),'pending',len(pending),flush=True)
    t0=time.time()
    for idx,t in enumerate(pending):
        payload,att=run_one(t,0,out,mh,ihh,ch,args.timeout)
        # retry once only for infrastructure failures/timeouts/crash with no outcome/results
        if payload['category'] in ('timeout','crash','infrastructure_failure'):
            con.execute('INSERT INTO attempts(task_id,trial,attempt,rc,timed_out,error,wall_s,cpu_s,peak_rss_kb,ts) VALUES(?,?,?,?,?,?,?,?,?,?)',(t['task_id'],0,1,att['rc'],int(att['timed_out']),att['error'],att['wall_s'],att['cpu_s'],att['peak_rss_kb'],time.time())); con.commit()
            payload2,att2=run_one(t,1,out,mh,ihh,ch,args.timeout) if False else run_one(t,0,out,mh,ihh,ch,args.timeout)
            payload=payload2; att['attempt']=1
        con.execute('INSERT INTO attempts(task_id,trial,attempt,rc,timed_out,error,wall_s,cpu_s,peak_rss_kb,ts) VALUES(?,?,?,?,?,?,?,?,?,?)',(t['task_id'],0,att.get('attempt',0),att['rc'],int(att['timed_out']),att['error'],att['wall_s'],att['cpu_s'],att['peak_rss_kb'],time.time()))
        con.execute('INSERT OR REPLACE INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(t['task_id'],0,t['manifest_index'],t['program'],t['family'],mh,ihh,ch,payload['status'],payload['category'],payload['reward'],int(payload['scored']),json.dumps(payload,default=str))); con.commit()
        print(f"{idx+1}/{len(pending)} {t['task_id']} {t['family']} -> {payload['category']} reward={payload['reward']} wall={payload['wall_s']}s",flush=True)
    con.close(); print('DONE elapsed',round(time.time()-t0,1))
if __name__=='__main__': main()
