"""Durable resumable Phase40 runner: 20 public AutumnBench MFP tasks for arms A/B/C."""
from __future__ import annotations
import argparse, hashlib, json, os, resource, sqlite3, subprocess, time
from pathlib import Path
BENCH=Path('/Users/harshvardhansinghshekhawat/autumnbench-pilot'); DATA=BENCH/'python_examples/autumnbench/example_benchmark'; PY=BENCH/'venv/bin/python'; WORK=Path('/Users/harshvardhansinghshekhawat/phase40-autumnbench-transfer')
MANIFEST=DATA/'manifest_public.json'; OFFICIAL_COMMIT='d0d4e9251151778415cc5195c5dfb8296a5ded24'
def sha(x): return hashlib.sha256(x if isinstance(x,bytes) else json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()
def load_tasks():
 m=json.loads(MANIFEST.read_text()); out=[]
 for i,f in enumerate(m['files']):
  if f['type']=='masked_frame_prediction': out.append({'manifest_index':i,'task_id':f['id'],'program':f['program'],'family':f['type']})
 assert len(out)==20; return out,m
def impl_hashes():
 files=['phase40/adapter.py','phase40/c_bridge.py','phase40/run_tasks.py','phase39/full_adapter.py','phase37/grid.py','phase37/learner.py']
 return {f:sha((WORK/f).read_bytes()) for f in files}
def config(arm): return {'official_commit':OFFICIAL_COMMIT,'phase39_results_commit':'d36593c','phase39_frozen_commit':'154b145','arm':arm,'trials':1,'max_interaction_steps':200,'max_explore_actions':100,'render_mode':'text','seed':0,'stack_frames':'official default true','per_task_timeout_s':180,'cpu_only':True,'llm_calls':0,'policy':'A=frozen Phase39 full_adapter Phase37 GridLearner fixed plan; B=Phase39 Arm C bridge on fixed identical plan; C=bridge plus legal timing/click probes<=100 actions','manifest_tasks':20,'pilot_task_id':'2ARJ7'}
def init_db(db):
 con=sqlite3.connect(db,timeout=60); con.execute('PRAGMA journal_mode=WAL'); con.execute('PRAGMA synchronous=FULL')
 con.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
 con.execute('CREATE TABLE IF NOT EXISTS tasks(task_id TEXT,arm TEXT,trial INTEGER,program TEXT,manifest_index INTEGER,manifest_hash TEXT,impl_hash TEXT,config_hash TEXT,status TEXT,category TEXT,reward REAL,scored INTEGER,payload TEXT,PRIMARY KEY(task_id,arm,trial))')
 con.execute('CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY AUTOINCREMENT,task_id TEXT,arm TEXT,attempt INTEGER,rc INTEGER,timed_out INTEGER,error TEXT,wall_s REAL,cpu_s REAL,peak_rss_kb INTEGER,ts REAL)')
 con.commit(); return con
def classify(outcome,reward,results_exists,timed,rc):
 if timed: return 'timeout',False,None
 if outcome is None and not results_exists: return 'infrastructure_failure',False,None
 if outcome is not None and outcome.get('status')=='UNKNOWN': return 'unknown_no_submission',False,None
 if reward is not None:
  if reward>=0.999: return 'full_credit',True,reward
  if reward>0: return 'partial_credit',True,reward
  if reward==0: return 'submitted_zero',True,reward
  return 'submitted_negative',True,reward
 if outcome is not None and outcome.get('status')=='submitted': return 'submitted_but_no_score',False,None
 return 'unsupported_interface',False,None
def run_one(task,arm,outdir,mh,ihh,ch,timeout):
 tdir=(outdir/f"arm_{arm}"/f"task_{task['task_id']}_t0").resolve(); tdir.mkdir(parents=True,exist_ok=True); (tdir/'logs').mkdir(exist_ok=True)
 launch=time.time(); env=os.environ.copy(); env.update({'PHASE40_ARM':arm,'PHASE40_TASK_DIR':str(tdir),'PHASE39_TASK_DIR':str(tdir),'AUTUMN_TASK_START_EPOCH':str(launch),'PYTHONPATH':f"{WORK}:{BENCH}"})
 agent='autumn_full_audit_adapter' if arm=='A' else 'autumn_phase40_adapter'
 cmd=[str(PY),'-m','python_examples.autumnbench.run_no_server',f'agent={agent}',f"envs=[{task['program']}]",'task_name=mfp',f"data_dir={DATA}",f"output_csv={(tdir/'results.csv').resolve()}",f"logging_path={(tdir/'logs').resolve()}",'max_interaction_steps=200','render_mode=text','seed=0',f'hydra.run.dir={(tdir/"hydra_run").resolve()}']
 before=resource.getrusage(resource.RUSAGE_CHILDREN); rc=None; timed=False; err=None; stdout=stderr=''
 try:
  proc=subprocess.run(cmd,cwd=str(BENCH),env=env,capture_output=True,text=True,timeout=timeout); rc=proc.returncode; stdout=proc.stdout; stderr=proc.stderr
 except subprocess.TimeoutExpired as exc:
  timed=True; err='timeout'; stdout=(exc.stdout or '') if isinstance(exc.stdout,str) else ''; stderr=(exc.stderr or '') if isinstance(exc.stderr,str) else ''
 except Exception as exc: rc=-1; err=f'{type(exc).__name__}:{exc}'
 end=time.time(); after=resource.getrusage(resource.RUSAGE_CHILDREN)
 (tdir/'task_stdout.log').write_text(stdout or ''); (tdir/'task_stderr.log').write_text(stderr or '')
 cpu=(after.ru_utime-before.ru_utime)+(after.ru_stime-before.ru_stime); peak=after.ru_maxrss
 outcome=None
 if (tdir/'adapter_outcome.json').exists():
  try: outcome=json.loads((tdir/'adapter_outcome.json').read_text())
  except Exception: outcome=None
 reward=None; results_exists=(tdir/'results.csv').exists()
 if results_exists:
  try:
   lines=(tdir/'results.csv').read_text().strip().splitlines()
   if len(lines)>=2: reward=float(lines[1].split(',')[1])
  except Exception: reward=None
 events=[]
 if (tdir/'adapter_events.jsonl').exists():
  for l in (tdir/'adapter_events.jsonl').read_text().splitlines():
   try: events.append(json.loads(l))
   except Exception: pass
 cat,scored,reward_val=classify(outcome,reward,results_exists,timed,rc)
 tracep=tdir/'exploration_trace.json'; trace=json.loads(tracep.read_text()) if tracep.exists() else None
 predp=tdir/'prediction_record.json'; pred=json.loads(predp.read_text()) if predp.exists() else None
 payload={'task_id':task['task_id'],'program':task['program'],'family':task['family'],'manifest_index':task['manifest_index'],'trial':0,'arm':arm,'manifest_hash':mh,'impl_hash':ihh,'config_hash':ch,'status':'completed' if cat not in ('timeout','crash','infrastructure_failure') else cat,'category':cat,'reward':reward_val,'official_reward_csv':reward,'scored':bool(scored),'rc':rc,'timed_out':timed,'error':err,'wall_s':round(end-launch,4),'cpu_s':round(cpu,4),'peak_rss_kb':int(peak),'outcome':outcome,'prediction_record':pred,'exploration_trace':trace,'adapter_event_count':len(events),'events_epochs':[{'event':e.get('event'),'epoch':e.get('epoch')} for e in events],'task_dir':str(tdir),'cmd':cmd}
 return payload,{'task_id':task['task_id'],'arm':arm,'attempt':0,'rc':rc,'timed_out':timed,'error':err,'wall_s':payload['wall_s'],'cpu_s':payload['cpu_s'],'peak_rss_kb':peak}
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--arms',default='A,B,C'); ap.add_argument('--timeout',type=float,default=180.0); ap.add_argument('--only',default=''); ap.add_argument('--limit',type=int); args=ap.parse_args()
 out=args.out.resolve(); out.mkdir(parents=True,exist_ok=True); db=out/'run.sqlite3'; con=init_db(db); tasks,man=load_tasks(); mh=sha(man); ih=impl_hashes(); ihh=sha(ih); arms=[a.strip() for a in args.arms.split(',') if a.strip()]; ch=sha({a:config(a) for a in arms})
 for k,v in [('manifest_hash',mh),('impl_hash',ihh),('impl_hashes',ih),('config_hash',ch),('config',{a:config(a) for a in arms}),('official_commit',OFFICIAL_COMMIT),('manifest_source',str(MANIFEST))]: con.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(k,json.dumps(v,sort_keys=True)))
 con.commit()
 valid={(tid,arm,tr) for tid,arm,tr,m,im,cf,status in con.execute('SELECT task_id,arm,trial,manifest_hash,impl_hash,config_hash,status FROM tasks') if m==mh and im==ihh and cf==ch and status not in ('timeout','infrastructure_failure')}
 only=set(args.only.split(',')) if args.only else None; pending=[(t,arm) for arm in arms for t in tasks if (t['task_id'],arm,0) not in valid and (not only or t['task_id'] in only)]
 if args.limit: pending=pending[:args.limit]
 print('DB',db,'pending',len(pending),'valid',len(valid),flush=True)
 for idx,(t,arm) in enumerate(pending):
  payload,att=run_one(t,arm,out,mh,ihh,ch,args.timeout)
  con.execute('INSERT INTO attempts(task_id,arm,attempt,rc,timed_out,error,wall_s,cpu_s,peak_rss_kb,ts) VALUES(?,?,?,?,?,?,?,?,?,?)',(t['task_id'],arm,0,att['rc'],int(att['timed_out']),att['error'],att['wall_s'],att['cpu_s'],att['peak_rss_kb'],time.time()))
  con.execute('INSERT OR REPLACE INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(t['task_id'],arm,0,t['program'],t['manifest_index'],mh,ihh,ch,payload['status'],payload['category'],payload['reward'],int(payload['scored']),json.dumps(payload,default=str))); con.commit()
  print(f"{idx+1}/{len(pending)} {arm} {t['task_id']} {t['program']} -> {payload['category']} reward={payload['reward']} wall={payload['wall_s']}s",flush=True)
 con.close()
if __name__=='__main__': main()
