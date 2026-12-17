from __future__ import annotations
import argparse, hashlib, json, multiprocessing as mp, sqlite3, sys, time, traceback
from pathlib import Path
from phase28.bench import worlds
from phase32.discovery import run_baseline_active, rollout_model, build_pool
from phase33.selector import rollout_gate
from phase34.elimination import run_selector
import phase34.elimination as E34
from phase36.oracle import is_equiv36
from phase36.rules import build_pool36
LABELS=('a','b','c','d')
def sha(x): return hashlib.sha256(x if isinstance(x,bytes) else json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()
def _met(preds,truth,h):
    ans=sum(len(p[:h]) for p in preds); wr=sum(a!=b for p,y in zip(preds,truth) for a,b in zip(p[:h],y[:h])); ex=all(p[:h]==y[:h] for p,y in zip(preds,truth))
    return {'answered':ans,'wrong':wr,'exact':int(ex),'coverage_pct':round(100*ans/(2*h),4),'error_pct_answered':round(100*wr/ans,4) if ans else None}
def _traj_bad(preds,truth,h=80):
    out=[]
    for ti,(p,y) in enumerate(zip(preds,truth)):
        fw=None; fu=None
        for i in range(min(len(p),h)):
            if p[i]!=y[i]: fw={'step':i+1,'pred':p[i],'obs':y[i]}; break
        if len(p)<h: fu={'step':len(p)+1,'pred':None,'obs':y[len(p)] if len(p)<len(y) else None}
        out.append({'first_wrong':fw,'first_unanswered':fu})
    return out
def _job(args):
    world,subset,manifest_hash,impl_hash,config_hash=args
    try:
        from phase32.experiment import _late_pair_tick
        tickfn=_late_pair_tick if world.get('phase32_control') else None
        tapes=worlds.W.tapes(world)
        if tickfn is None: truth=[worlds.trace(world,t) for t in tapes]
        else:
            truth=[]
            for t in tapes:
                z=tuple(world['init']); ys=[]
                for a in t: z=tickfn(world,z,a); ys.append(z[0])
                truth.append(ys)
        envA,resA,cpuA=run_baseline_active(world,tickfn=tickfn)
        rows={}
        for arm in ('A','D'):
            t0=time.process_time()
            if arm=='D':
                orig=E34.build_pool
                def patched(tree,**kw): return build_pool36(tree)
                E34.build_pool=patched
                try: r=run_selector(world,'repeated',tickfn=tickfn,baseline=(envA,resA,cpuA))
                finally: E34.build_pool=orig
            else:
                r=run_selector(world,'repeated',tickfn=tickfn,baseline=(envA,resA,cpuA))
            sel=r['selected']; preds=r['preds']; pool=r['pool']; tree=r['tree']
            correct=False; unres=False
            if sel is not None: correct,unres=is_equiv36(world,sel[2],truth,tapes,tickfn=tickfn)
            cpu=cpuA+r['stats']['cpu_s']
            rows[arm]={'world_id':world['id'],'family':world['family'],'subset':subset,'arm':arm,'manifest_hash':manifest_hash,'impl_hash':impl_hash,'config_hash':config_hash,
                       'status':'PROVISIONAL' if sel else 'UNKNOWN','selected_descriptor':sel[2] if sel else None,'selected_correct':bool(correct),'selected_unresolved':bool(unres),
                       'actions':len(tree.edges),'cpu_s':round(cpu,4),'pool_size':len(pool),'pool_hash':r['stats']['pool_hash'],'trace_hash':r['stats']['trace_hash'],
                       'metrics':{'80':_met(preds,truth,80),'1000':_met(preds,truth,1000)},'trajectory_first_events':_traj_bad(preds,truth,80),
                       'stats':{k:v for k,v in r['stats'].items() if k in ['probe_actions','baseline_continuation_actions','experiments_executed','trigger_rounds','refit_final','pool_size','extra_retained','elapsed_s']}}
        return list(rows.values()),None
    except Exception as exc:
        return None,{'world_id':world.get('id'),'error':f'{type(exc).__name__}:{exc}','trace':traceback.format_exc()[-1500:]}
def _init(p):
    con=sqlite3.connect(p,timeout=60); con.execute('PRAGMA journal_mode=WAL'); con.execute('PRAGMA synchronous=FULL')
    con.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS results(world_id TEXT,arm TEXT,manifest_hash TEXT,impl_hash TEXT,config_hash TEXT,status TEXT,payload TEXT,PRIMARY KEY(world_id,arm))')
    con.execute('CREATE TABLE IF NOT EXISTS failures(id INTEGER PRIMARY KEY AUTOINCREMENT,world_id TEXT,error TEXT,trace TEXT,ts REAL)'); con.commit(); return con
def run(outdir,wlist,subset,manifest_hash,impl_hash,config_hash,jobs=4,limit=None,outname=None):
    outdir=Path(outdir); outdir.mkdir(parents=True,exist_ok=True); dbp=outdir/((outname or subset)+'.sqlite3'); con=_init(dbp)
    for k,v in [('manifest_hash',manifest_hash),('impl_hash',impl_hash),('config_hash',config_hash),('subset',subset)]: con.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(k,json.dumps(v)))
    con.commit(); wl=wlist[:limit] if limit else wlist
    valid={}
    for wid,arm,mh,ih,ch,status,p in con.execute('SELECT world_id,arm,manifest_hash,impl_hash,config_hash,status,payload FROM results'):
        if mh==manifest_hash and ih==impl_hash and ch==config_hash and status!='ERROR': valid[(wid,arm)]=1
    pending=[w for w in wl if not all((w['id'],a) in valid for a in ('A','D'))]
    print('DB',dbp,'valid',len(valid),'pending worlds',len(pending),'/',len(wl),flush=True)
    t0=time.time(); done=0; tasks=[(w,subset,manifest_hash,impl_hash,config_hash) for w in pending]
    if tasks:
        with mp.get_context('fork').Pool(jobs,maxtasksperchild=8) as pool:
            for rows,err in pool.imap_unordered(_job,tasks,chunksize=1):
                if err:
                    con.execute('INSERT INTO failures(world_id,error,trace,ts) VALUES(?,?,?,?)',(err['world_id'],err['error'],err.get('trace',''),time.time())); con.commit(); continue
                for row in rows:
                    con.execute('INSERT OR IGNORE INTO results VALUES(?,?,?,?,?,?,?)',(row['world_id'],row['arm'],row['manifest_hash'],row['impl_hash'],row['config_hash'],row['status'],json.dumps(row,default=str)))
                con.commit(); done+=1
                if done%10==0: print(subset,done,'/',len(tasks),round(time.time()-t0,1),flush=True)
    con.close(); print('DONE',subset,len(pending),'elapsed',round(time.time()-t0,1),flush=True)
def fresh_worlds(seeds=('phase36-fresh-mixed-v1','phase36-fresh-mixed-v2','phase36-fresh-mixed-v3'),target=420):
    # preserve canonical Phase28 family proportions while replacing overlaps
    canonical=worlds.gen('phase36-canonical-mix-proportions')
    from collections import Counter
    want=Counter(w['family'] for w in canonical)
    # existing overlaps across historical + phase33/34 fresh if manifests exist
    existing=set(w['id'] for s in ('fresh','repeat') for w in worlds.suites()[s]); sigs={worlds.signature(w) for s in ('fresh','repeat') for w in worlds.suites()[s]}
    for fp in ['/Users/harshvardhansinghshekhawat/phase33-verifier/reports/phase33-rule-selection/fresh_manifest.json','/Users/harshvardhansinghshekhawat/phase34-verifier/reports/phase34-sequential-elimination/fresh_manifest.json']:
        p=Path(fp)
        if p.exists():
            for w in json.loads(p.read_text()).get('worlds',[]): existing.add(w['id']); sigs.add(worlds.signature(w))
    out=[]; got=Counter(); per={}
    for seed in seeds:
        cases=worlds.gen(seed); kept=skip=0
        for w in cases:
            f=w['family']; sig=worlds.signature(w)
            if got[f]>=want[f] or sig in sigs or w['id'] in existing: skip+=1; continue
            got[f]+=1; sigs.add(sig); existing.add(w['id']); out.append(w); kept+=1
            if len(out)>=target: break
        per[seed]={'kept':kept,'skipped':skip}
        if len(out)>=target: break
    meta={'count':len(out),'target':target,'family_counts':dict(Counter(w['family'] for w in out)),'desired_counts':dict(want),'per_seed':per,'proportions_match':Counter(w['family'] for w in out)==want,'overlap_checked_against':['phase28_historical840','phase33_fresh420','phase34_fresh420'],'limitation':'same Phase28 generators; overlap replacements stratified to canonical family counts'}
    return out,meta
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--mode',required=True); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--jobs',type=int,default=4); ap.add_argument('--limit',type=int); ap.add_argument('--manifest',type=Path)
    args=ap.parse_args()
    if args.mode=='fresh_generate':
        ws,meta=fresh_worlds(); args.out.mkdir(parents=True,exist_ok=True); (args.out/'fresh_manifest.json').write_text(json.dumps({**meta,'worlds':ws},indent=1)); print(meta); sys.exit(0)
    if args.mode=='late':
        from phase32.experiment import late_trigger_worlds; wlist=late_trigger_worlds()
    elif args.mode=='fresh':
        fm=json.loads(Path('reports/phase36-rule-discovery-expansion/fresh_manifest.json').read_text()); wlist=fm['worlds']
    elif args.mode=='ids':
        ids=json.loads(args.manifest.read_text()); wm={w['id']:w for s in ('fresh','repeat') for w in worlds.suites()[s]}; wlist=[wm[i] for i in ids]
    else: wlist=[w for s in ('fresh','repeat') for w in worlds.suites()[s]]
    mh=sha([w['id'] for w in wlist]); ih=sha(Path('phase36/rules.py').read_bytes()+Path('phase36/experiment.py').read_bytes()); ch=sha({'selector':'frozen phase34 6f44642','budget':100}); run(args.out,wlist,args.mode,mh,ih,ch,args.jobs,args.limit)
