from __future__ import annotations
import argparse,hashlib,json,os,resource,sqlite3,subprocess,time
from pathlib import Path
BENCH=Path('/Users/harshvardhansinghshekhawat/autumnbench-pilot'); DATA=BENCH/'python_examples/autumnbench/example_benchmark'; PY=BENCH/'venv/bin/python'; WORK=Path('/Users/harshvardhansinghshekhawat/phase42-planning-change-detection'); MANIFEST=DATA/'manifest_public.json'; OFFICIAL='d0d4e9251151778415cc5195c5dfb8296a5ded24'
def sha(x): return hashlib.sha256(x if isinstance(x,bytes) else json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()
def tasks():
 m=json.loads(MANIFEST.read_text()); out=[]
 for i,f in enumerate(m['files']): out.append({'task_id':f['id'],'program':f['program'],'family':f['type'],'manifest_index':i})
 assert len(out)==60; return out,m
def impl():
 fs=['phase42/adapter.py','phase42/run_tasks.py','phase40/adapter.py','phase40/c_bridge.py','phase39/full_adapter.py','phase37/grid.py','phase37/learner.py']; return {f:sha((WORK/f).read_bytes()) for f in fs}
def init(db):
 con=sqlite3.connect(db,timeout=60); con.execute('PRAGMA journal_mode=WAL'); con.execute('PRAGMA synchronous=FULL')
 con.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL)'); con.execute('CREATE TABLE IF NOT EXISTS tasks(task_id TEXT,arm TEXT,trial INTEGER,program TEXT,family TEXT,manifest_index INTEGER,manifest_hash TEXT,impl_hash TEXT,config_hash TEXT,status TEXT,category TEXT,reward REAL,scored INTEGER,payload TEXT,PRIMARY KEY(task_id,arm,trial))'); con.execute('CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY AUTOINCREMENT,task_id TEXT,arm TEXT,attempt INTEGER,rc INTEGER,timed_out INTEGER,error TEXT,wall_s REAL,cpu_s REAL,peak_rss_kb INTEGER,ts REAL)'); con.commit(); return con
def classify(o,reward,re,to,rc):
 if to: return 'timeout',False,None
 if o is None: return ('infrastructure_failure',False,None) if re else ('infrastructure_failure',False,None)
 if o.get('status')=='UNKNOWN': return 'unknown_no_submission',False,None
 if reward is not None:
  if reward>=.999: return 'full_credit',True,reward
  if reward>0: return 'partial_credit',True,reward
  if reward==0: return 'submitted_zero',True,reward
  return 'submitted_negative',True,reward
 if o.get('status')=='submitted': return 'submitted_but_no_score',False,None
 return 'unsupported_interface',False,None
def run_one(t,arm,out,mh,ihh,ch,timeout,policy):
 td=(out/f'arm_{arm}'/f"task_{t['task_id']}_{t['family'].replace('masked_frame_prediction','mfp').replace('change_detection','cd')}_t0").resolve(); td.mkdir(parents=True,exist_ok=True); (td/'logs').mkdir(exist_ok=True)
 launch=time.time(); env=os.environ.copy(); env.update({'PHASE42_TASK_DIR':str(td),'PHASE42_CD_POLICY':policy,'PHASE40_TASK_DIR':str(td),'PHASE39_TASK_DIR':str(td),'AUTUMN_TASK_START_EPOCH':str(launch),'PYTHONPATH':f'{WORK}:{BENCH}'})
 agent='autumn_full_audit_adapter' if arm=='baseline' else 'autumn_phase42_v1_adapter'; tn=t['family'].replace('masked_frame_prediction','mfp').replace('change_detection','cd')
 cmd=[str(PY),'-m','python_examples.autumnbench.run_no_server',f'agent={agent}',f"envs=[{t['program']}]",f'task_name={tn}',f'data_dir={DATA}',f"output_csv={(td/'results.csv').resolve()}",f"logging_path={(td/'logs').resolve()}",'max_interaction_steps=200','render_mode=text','seed=0',f'hydra.run.dir={(td/"hydra_run").resolve()}']
 b=resource.getrusage(resource.RUSAGE_CHILDREN); rc=None; to=False; err=None; so=se=''
 try:
  p=subprocess.run(cmd,cwd=str(BENCH),env=env,capture_output=True,text=True,timeout=timeout); rc=p.returncode; so=p.stdout; se=p.stderr
 except subprocess.TimeoutExpired as e: to=True; err='timeout'; so=(e.stdout or '') if isinstance(e.stdout,str) else ''; se=(e.stderr or '') if isinstance(e.stderr,str) else ''
 except Exception as e: rc=-1; err=f'{type(e).__name__}:{e}'
 end=time.time(); a=resource.getrusage(resource.RUSAGE_CHILDREN); (td/'task_stdout.log').write_text(so or ''); (td/'task_stderr.log').write_text(se or '')
 cpu=(a.ru_utime-b.ru_utime)+(a.ru_stime-b.ru_stime); peak=a.ru_maxrss
 outcome=json.loads((td/'adapter_outcome.json').read_text()) if (td/'adapter_outcome.json').exists() else None
 reward=None; re=(td/'results.csv').exists()
 if re:
  try:
   ls=(td/'results.csv').read_text().strip().splitlines()
   if len(ls)>=2: reward=float(ls[1].split(',')[1])
  except Exception: pass
 cat,scored,rv=classify(outcome,reward,re,to,rc)
 plan=json.loads((td/'planning_record.json').read_text()) if (td/'planning_record.json').exists() else None
 ev=[]; ep=td/'phase42_events.jsonl'
 if ep.exists():
  for l in ep.read_text().splitlines():
   try: ev.append(json.loads(l))
   except Exception: pass
 payload={'task_id':t['task_id'],'program':t['program'],'family':t['family'],'manifest_index':t['manifest_index'],'arm':arm,'policy':policy,'category':cat,'reward':rv,'official_reward_csv':reward,'scored':bool(scored),'rc':rc,'timed_out':to,'error':err,'wall_s':round(end-launch,4),'cpu_s':round(cpu,4),'peak_rss_kb':int(peak),'outcome':outcome,'planning_record':plan,'events':ev,'manifest_hash':mh,'impl_hash':ihh,'config_hash':ch,'task_dir':str(td)}
 return payload,{'task_id':t['task_id'],'arm':arm,'attempt':0,'rc':rc,'timed_out':to,'error':err,'wall_s':payload['wall_s'],'cpu_s':payload['cpu_s'],'peak_rss_kb':peak}
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--arms',default='baseline,V1'); ap.add_argument('--families',default=''); ap.add_argument('--policy',default='v1'); ap.add_argument('--timeout',type=float,default=180); ap.add_argument('--limit',type=int); args=ap.parse_args(); out=args.out.resolve(); out.mkdir(parents=True,exist_ok=True); db=out/'run.sqlite3'; con=init(db); ts,man=tasks(); mh=sha(man); ih=impl(); ihh=sha(ih); arms=[a.strip() for a in args.arms.split(',') if a.strip()]; fams=set(args.families.split(',')) if args.families else None; ch=sha({'arms':arms,'policy':args.policy,'timeout':args.timeout,'ceiling':100,'official':OFFICIAL})
 for k,v in [('manifest_hash',mh),('impl_hashes',ih),('impl_hash',ihh),('config_hash',ch),('config',{'arms':arms,'policy':args.policy,'ceiling':100,'families':args.families,'official':OFFICIAL})]: con.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(k,json.dumps(v,sort_keys=True)))
 con.commit(); valid={(tid,a) for tid,a,m,i,c,s in con.execute('SELECT task_id,arm,manifest_hash,impl_hash,config_hash,status FROM tasks') if m==mh and i==ihh and c==ch and s not in ('timeout','infrastructure_failure')}
 pend=[(t,a) for a in arms for t in ts if (fams is None or t['family'] in fams) and (t['task_id'],a) not in valid]
 if args.limit: pend=pend[:args.limit]
 for i,(t,a) in enumerate(pend):
  pay,att=run_one(t,a,out,mh,ihh,ch,args.timeout,args.policy)
  con.execute('INSERT INTO attempts(task_id,arm,attempt,rc,timed_out,error,wall_s,cpu_s,peak_rss_kb,ts) VALUES(?,?,?,?,?,?,?,?,?,?)',(t['task_id'],a,0,att['rc'],int(att['timed_out']),att['error'],att['wall_s'],att['cpu_s'],att['peak_rss_kb'],time.time()))
  con.execute('INSERT OR REPLACE INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(t['task_id'],a,0,t['program'],t['family'],t['manifest_index'],mh,ihh,ch,'completed',pay['category'],pay['reward'],int(pay['scored']),json.dumps(pay,default=str))); con.commit()
  print(f"{i+1}/{len(pend)} {a} {t['task_id']} {t['family']} -> {pay['category']} reward={pay['reward']} wall={pay['wall_s']}s",flush=True)
 con.close()
if __name__=='__main__': main()
