from __future__ import annotations
import argparse, hashlib, json, multiprocessing as mp, os, sqlite3, subprocess, sys, time, traceback
from pathlib import Path
from phase28.bench import worlds
from phase32.discovery import run_baseline_active, run_arm_b, rollout_model
from phase33.audit54 import is_equiv
from phase33.selector import rollout_gate
from phase34.elimination import run_selector
SELECTOR_FILE='phase34/elimination.py'
CONFIG={'bfs_state_cap':20000,'bfs_time_cap_s':0.12,'max_pair_bfs_per_round':48,'max_score_classes':32,
        'score':'(scored_classes-largest_outcome_group)/new_real_cost','ranking':'frozen Phase32 B original complexity/repr',
        'budget':100,'snapshot_restore':'free/existing edges free; new real edges charged','gate':'unanimous survivors stop at first disagreeing output'}
def sha(x): return hashlib.sha256(x if isinstance(x,bytes) else json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()
def build_manifest():
    wlist=[w for s in ('fresh','repeat') for w in worlds.suites()[s]]
    assert len(wlist)==840 and len({w['id'] for w in wlist})==840
    tapes_digest=[sha(worlds.W.tapes(w)) for w in wlist]
    manifest={'schema':'phase34_fixed840_manifest_v1','n':840,'ids':[w['id'] for w in wlist],'worlds_digest':sha(wlist),'tapes_digest':sha(tapes_digest),'first_id':wlist[0]['id']}
    # verify against frozen Phase32 raw manifest identities/tapes
    p32=Path('/Users/harshvardhansinghshekhawat/phase32-verifier/reports/phase32-compositional-rule-discovery/raw/final/full840.jsonl')
    checks={'phase32_rows_exist':p32.exists()}
    if p32.exists():
        rows=[json.loads(l) for l in p32.read_text().splitlines()]
        checks['phase32_ids_match']=({r['id'] for r in rows}==set(manifest['ids']))
        checks['phase32_rows_840']=len(rows)==840
        by={r['id']:r for r in rows}
        checks['phase32_tapes_match']=all(by[wid].get('tapes_digest')==tapes_digest[i] for i,wid in enumerate(manifest['ids']))
        checks['phase32_baseline_sum']={'exact80':sum(r['B']['metrics']['80']['exact'] for r in rows),'exact1000':sum(r['B']['metrics']['1000']['exact'] for r in rows),
            'answered80':sum(r['B']['metrics']['80']['answered'] for r in rows),'wrong80':sum(r['B']['metrics']['80']['wrong'] for r in rows)}
    manifest['phase32_checks']=checks
    return wlist,manifest,checks
def impl_hashes():
    files=[SELECTOR_FILE,'phase32/discovery.py','phase32/compose.py','phase33/audit54.py','phase33/selector.py','phase34_fixed/run_fixed.py']
    h={p:sha(Path(p).read_bytes()) for p in files}
    try:
        frozen=subprocess.check_output(['git','show','6f44642:'+SELECTOR_FILE])
        h['selector_matches_6f44642']=(sha(frozen)==h[SELECTOR_FILE])
    except Exception: h['selector_matches_6f44642']=None
    return h
def _first_bad(preds,truth,h):
    for ti,(p,y) in enumerate(zip(preds,truth)):
        for i in range(min(len(p),h)):
            if i>=len(y) or p[i]!=y[i]: return {'tape':ti,'step':i+1,'kind':'wrong'}
        if len(p)<h: return {'tape':ti,'step':len(p)+1,'kind':'unanswered'}
    return None
def _met(preds,truth,h):
    ans=sum(len(p[:h]) for p in preds); wr=sum(a!=b for p,y in zip(preds,truth) for a,b in zip(p[:h],y[:h])); ex=all(p[:h]==y[:h] for p,y in zip(preds,truth))
    return {'answered':ans,'wrong':wr,'exact':int(ex),'coverage_pct':round(100*ans/(2*h),4),'error_pct_answered':round(100*wr/ans,4) if ans else None}
def _matched(pb,pa,truth,h=80):
    k=wb=wa=0
    for b,a,y in zip(pb,pa,truth):
        n=min(len(b),len(a),h)
        wb+=sum(1 for i in range(n) if b[i]!=y[i]); wa+=sum(1 for i in range(n) if a[i]!=y[i]); k+=n
    return {'matched_answered':k,'base_wrong':wb,'arm_wrong':wa}
def job(args):
    world,subset,manifest_hash,ihash,chash=args
    try:
        tapes=worlds.W.tapes(world); truth=[worlds.trace(world,t) for t in tapes]
        envA,resA,cpuA=run_baseline_active(world)
        treeB,poolB,statsB,selB,predB,cpuB=run_arm_b(world,envA,resA,tapes)
        okB,unB=is_equiv(world,selB[2] if selB else None,truth,tapes) if selB else (False,False)
        r=run_selector(world,'repeated',baseline=(envA,resA,cpuA)); poolP=r['pool']; selP=r['selected']; predP=r['preds']
        okP,unP=is_equiv(world,selP[2] if selP else None,truth,tapes) if selP else (False,False)
        gate=rollout_gate(poolP,tapes)
        # regression diagnostics
        exB=_met(predB,truth,80)['exact']; exP=_met(predP,truth,80)['exact']
        regdiag=None
        if exB and not exP:
            first=_first_bad(predP,truth,80); avail=False; unres=len(poolP)>2000
            if not unres:
                for m,_ in poolP[:2000]:
                    eq,un=is_equiv(world,m[2],truth,tapes)
                    if eq: avail=True; break
                    if un: unres=True
            regdiag={'first_bad':first,'correct_candidate_available':avail,'available_audit_unresolved':unres,'pool_size':len(poolP)}
        def rec(arm,sel,ok,un,preds,actions,cpu,pool_size,pool_hash,trace_hash,extra):
            d={'world_id':world['id'],'family':world['family'],'subset':subset,'arm':arm,'manifest_hash':manifest_hash,'impl_hash':ihash,'config_hash':chash,
               'status':'PROVISIONAL' if sel else 'UNKNOWN','selected_descriptor':sel[2] if sel else None,'selected_correct':bool(ok),'selected_unresolved':bool(un),
               'actions':int(actions),'cpu_s':round(float(cpu),4),'pool_size':pool_size,'pool_hash':pool_hash,'trace_hash':trace_hash,
               'metrics':{'80':_met(preds,truth,80),'1000':_met(preds,truth,1000)},'matched_vs_B32_80':_matched(predB,preds,truth,80)}
            d.update(extra); return d
        rows=[]
        rows.append(rec('B32',selB,okB,unB,predB,len(envA.edges),cpuA+cpuB,len(poolB),sha([repr(m[2]) for m,_ in poolB]),None,{'arm_cpu_s':round(cpuB,4),'evidence_digest':sha(envA.edges),'regression_diag':regdiag}))
        rows.append(rec('P34',selP,okP,unP,predP,len(r['tree'].edges),cpuA+r['stats']['cpu_s'],len(poolP),r['stats']['pool_hash'],r['stats']['trace_hash'],{'arm_cpu_s':r['stats']['cpu_s'],'stats':{k:v for k,v in r['stats'].items() if k!='prefix_stats'},'logs_digest':sha(r['logs']),'regression_diag':regdiag}))
        rows.append(rec('GATE',selP,okP,unP,gate,len(r['tree'].edges),cpuA+r['stats']['cpu_s'],len(poolP),r['stats']['pool_hash'],r['stats']['trace_hash'],{'arm_cpu_s':r['stats']['cpu_s'],'abstained80':_met(gate,truth,80)['answered']<160,'secondary':True}))
        return rows,None
    except Exception as exc:
        return None,{'world_id':world['id'],'error':f'{type(exc).__name__}:{exc}','trace':traceback.format_exc()[-1200:]}
def _db(path):
    con=sqlite3.connect(path,timeout=60); con.execute('PRAGMA journal_mode=WAL'); con.execute('PRAGMA synchronous=FULL')
    con.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS results(world_id TEXT, arm TEXT, manifest_hash TEXT, impl_hash TEXT, config_hash TEXT, status TEXT, payload TEXT, PRIMARY KEY(world_id,arm))')
    con.execute('CREATE TABLE IF NOT EXISTS failures(id INTEGER PRIMARY KEY AUTOINCREMENT, world_id TEXT, error TEXT, trace TEXT, ts REAL)')
    con.execute('CREATE TABLE IF NOT EXISTS attempts(world_id TEXT, arm TEXT, n INTEGER, PRIMARY KEY(world_id,arm))')
    con.commit(); return con
def run(outdir,worlds_list,manifest,manifest_hash,ihash,chash,jobs=4,interrupt_after_rows=None,world_limit=None,outname='fixed840',ihdict=None):
    outdir=Path(outdir); outdir.mkdir(parents=True,exist_ok=True); dbp=outdir/f'{outname}.sqlite3'; con=_db(dbp)
    for k,v in [('manifest_hash',manifest_hash),('impl_hash',ihash),('config_hash',chash),('manifest',manifest),('impl_hashes',ihdict or {}),('config',CONFIG)]: con.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(k,json.dumps(v,sort_keys=True)))
    con.commit()
    wlist=worlds_list[:world_limit] if world_limit else worlds_list
    valid={}
    for wid,arm,mh,ih,ch,status,payload in con.execute('SELECT world_id,arm,manifest_hash,impl_hash,config_hash,status,payload FROM results'):
        if mh==manifest_hash and ih==ihash and ch==chash and status!='ERROR': valid[(wid,arm)]=json.loads(payload)
    # pending worlds missing any of primary arms or gate (include gate for interruption resumability)
    pending=[w for w in wlist if not all((w['id'],a) in valid for a in ('B32','P34','GATE'))]
    print(f'DB={dbp} valid_rows={len(valid)} pending_worlds={len(pending)}/{len(wlist)}',flush=True)
    tasks=[(w,w.get('subset','full840'),manifest_hash,ihash,chash) for w in pending]
    rows_written=len(valid); t0=time.time(); stopped=False
    if tasks:
        with mp.get_context('fork').Pool(jobs,maxtasksperchild=12) as pool:
            it=pool.imap_unordered(job,tasks,chunksize=1)
            while True:
                try: res,err=next(it)
                except StopIteration: break
                if err is not None:
                    con.execute('INSERT INTO failures(world_id,error,trace,ts) VALUES(?,?,?,?)',(err['world_id'],err['error'],err.get('trace',''),time.time())); con.commit(); continue
                for row in res:
                    # preserve already-valid row; atomic per-row commit
                    con.execute('INSERT OR IGNORE INTO results VALUES(?,?,?,?,?,?,?)',(row['world_id'],row['arm'],row['manifest_hash'],row['impl_hash'],row['config_hash'],row['status'],json.dumps(row,default=str)))
                    if row['arm'] in ('B32','P34'): con.execute('INSERT INTO attempts(world_id,arm,n) VALUES(?,?,1) ON CONFLICT(world_id,arm) DO UPDATE SET n=n+1',(row['world_id'],row['arm']))
                    con.commit(); rows_written+=1
                if (rows_written-len(valid)) and (rows_written-len(valid))%10==0: print('rows',rows_written,'pending',len(tasks),'elapsed',round(time.time()-t0,1),flush=True)
                if interrupt_after_rows is not None and (rows_written-len(valid))>=interrupt_after_rows:
                    pool.terminate(); pool.join(); stopped=True; print('INTERRUPTED after committed rows',rows_written,flush=True); break
    con.close()
    return {'db':str(dbp),'valid_rows':len(valid),'pending_worlds':len(pending),'stopped':stopped,'elapsed_s':round(time.time()-t0,2)}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--jobs',type=int,default=4)
    ap.add_argument('--interrupt-after-rows',type=int); ap.add_argument('--world-limit',type=int); ap.add_argument('--outname',default='fixed840')
    args=ap.parse_args()
    wlist,manifest,checks=build_manifest(); mh=sha(manifest); ih=impl_hashes(); ihash=sha(ih); ch=sha(CONFIG)
    print('manifest',mh,'impl',ihash,'config',ch,'checks',checks,flush=True)
    if ih.get('selector_matches_6f44642') is not True: raise SystemExit('selector does not match frozen 6f44642')
    r=run(args.out,wlist,manifest,mh,ihash,ch,args.jobs,args.interrupt_after_rows,args.world_limit,args.outname,ih); print(json.dumps(r,indent=1))
if __name__=='__main__': main()
