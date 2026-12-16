"""Phase33 arms A-E: frozen B, revised ranking, new selector probes (shared C/D/E trace), disagreement gate."""
from __future__ import annotations
import argparse, hashlib, json, multiprocessing as mp, sys, time, traceback
from pathlib import Path
from phase28.bench import worlds
from phase32.discovery import run_baseline_active, run_arm_b, rollout_model, select_pool, complexity
from phase32.oracle import audit_pool, decode
from phase33.selector import run_new_policy, revised_rank, orig_rank, rollout_gate, normalized_complexity
from phase33.audit54 import is_equiv, desc_key, _all_worlds
from phase32.experiment import late_trigger_worlds, _late_pair_tick
TARGET=('cooldown_latch','delay_window','alternate_bounds')
ARMS=('A','B','C','D','E')
def _digest(x): return hashlib.sha256(json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()[:20]
def _metrics(preds,truth,h):
    ans=sum(len(p[:h]) for p in preds); wr=sum(a!=b for p,y in zip(preds,truth) for a,b in zip(p[:h],y[:h])); ex=all(p[:h]==y[:h] for p,y in zip(preds,truth))
    return {'answered':ans,'wrong':wr,'exact':int(ex),'coverage_pct':round(100*ans/(2*h),4),'error_pct_answered':round(100*wr/ans,4) if ans else None}
def _sel_ok(world,desc,truth,tapes):
    if desc is None: return False,False
    return is_equiv(world,desc,truth,tapes)
def _pool_available(descs,world,truth,tapes,limit=2000):
    for d in descs[:limit]:
        eq,unres=is_equiv(world,d,truth,tapes)
        if eq: return True,False
    return False, (len(descs)>limit)
def run_world(world,subset):
    rec={'id':world['id'],'family':world['family'],'level':world.get('level'),'subset':subset}
    tickfn=_late_pair_tick if world.get('phase32_control') else None
    tapes=worlds.W.tapes(world)
    if tickfn is None: truth=[worlds.trace(world,t) for t in tapes]
    else:
        truth=[]
        for t in tapes:
            z=tuple(world['init']); ys=[]
            for a in t: z=tickfn(world,z,a); ys.append(z[0])
            truth.append(ys)
    rec['truth_digest']=_digest(truth)
    t0=time.process_time()
    try:
        envA,resA,cpuA=run_baseline_active(world,tickfn=tickfn)
        treeB,poolB,statsB,selA,predA,cpuB=run_arm_b(world,envA,resA,tapes,tickfn=tickfn)
        # revision B
        poolB_rev=revised_rank(poolB); selB=poolB_rev[0][0] if poolB_rev else None
        predB=rollout_model(selB,tapes)
        descsB=[m[2] for m,_ in poolB]
        availB,unresB=_pool_available(descsB,world,truth,tapes)
        okA,unA=_sel_ok(world,selA[2] if selA else None,truth,tapes)
        okB,unB=_sel_ok(world,selB[2] if selB else None,truth,tapes)
        # new selector policy shared C/D/E trace/pool
        np=run_new_policy(world,tickfn=tickfn)
        poolNew=np['pool']; statsNew=np['stats']; treeNew=np['tree']
        poolNew_orig=orig_rank(poolNew); selC=poolNew_orig[0][0] if poolNew_orig else None
        poolNew_rev=revised_rank(poolNew); selD=poolNew_rev[0][0] if poolNew_rev else None
        predC=rollout_model(selC,tapes); predD=rollout_model(selD,tapes)
        predE=rollout_gate(poolNew,tapes)
        descsNew=[m[2] for m,_ in poolNew]
        availN,unresN=_pool_available(descsNew,world,truth,tapes)
        okC,unC=_sel_ok(world,selC[2] if selC else None,truth,tapes)
        okD,unD=_sel_ok(world,selD[2] if selD else None,truth,tapes)
        evdigA=_digest(envA.edges); evdigNew=_digest(treeNew.edges)
        commonB={'evidence_digest':evdigA,'pool_hash':_digest([repr(m[2]) for m,_ in poolB]),'pool_size':len(poolB),'search_stats':statsB}
        rec['A']={'status':'PROVISIONAL' if selA else 'UNKNOWN','actions':len(envA.edges),'cpu_s':round(cpuB,4),'selected_descriptor':selA[2] if selA else None,'selected_correct':bool(okA),'selected_unresolved':bool(unA),'available_correct':bool(availB),'audit_unresolved':bool(unresB),'metrics':{'80':_metrics(predA,truth,80),'1000':_metrics(predA,truth,1000)},'rollout_preds_digest':_digest(predA),**commonB}
        rec['B']={'status':'PROVISIONAL' if selB else 'UNKNOWN','actions':len(envA.edges),'cpu_s':round(cpuB,4),'selected_descriptor':selB[2] if selB else None,'selected_correct':bool(okB),'selected_unresolved':bool(unB),'available_correct':bool(availB),'audit_unresolved':bool(unresB),'metrics':{'80':_metrics(predB,truth,80),'1000':_metrics(predB,truth,1000)},'rollout_preds_digest':_digest(predB),**commonB}
        commonNew={'evidence_digest':evdigNew,'pool_hash':statsNew['pool_hash'],'pool_size':len(poolNew),'search_stats':{k:v for k,v in statsNew.items() if k!='logs'},'initial_probes_edges':statsNew['initial_probes_edges'],'probe_actions':statsNew['probe_actions']}
        rec['C']={'status':'PROVISIONAL' if selC else 'UNKNOWN','actions':len(treeNew.edges),'cpu_s':np['cpu_total'],'selected_descriptor':selC[2] if selC else None,'selected_correct':bool(okC),'selected_unresolved':bool(unC),'available_correct':bool(availN),'audit_unresolved':bool(unresN),'metrics':{'80':_metrics(predC,truth,80),'1000':_metrics(predC,truth,1000)},'rollout_preds_digest':_digest(predC),**commonNew}
        rec['D']={'status':'PROVISIONAL' if selD else 'UNKNOWN','actions':len(treeNew.edges),'cpu_s':np['cpu_total'],'selected_descriptor':selD[2] if selD else None,'selected_correct':bool(okD),'selected_unresolved':bool(unD),'available_correct':bool(availN),'audit_unresolved':bool(unresN),'metrics':{'80':_metrics(predD,truth,80),'1000':_metrics(predD,truth,1000)},'rollout_preds_digest':_digest(predD),**commonNew}
        rec['E']={'status':'PROVISIONAL' if poolNew else 'UNKNOWN','actions':len(treeNew.edges),'cpu_s':np['cpu_total'],'selected_descriptor':selD[2] if selD else None,'selected_correct':bool(okD),'selected_unresolved':bool(unD),'available_correct':bool(availN),'audit_unresolved':bool(unresN),'metrics':{'80':_metrics(predE,truth,80),'1000':_metrics(predE,truth,1000)},'rollout_preds_digest':_digest(predE),**commonNew}
    except Exception as exc:
        tb=traceback.format_exc()[-1500:]
        for a in ARMS:
            rec[a]={'status':'ERROR','error':f'{type(exc).__name__}:{exc}','trace':tb,'actions':0,'cpu_s':0,'metrics':{'80':_metrics([[],[]],truth,80),'1000':_metrics([[],[]],truth,1000)},'selected_correct':False,'available_correct':False,'selected_unresolved':False,'audit_unresolved':False}
    return rec
def _job(args):
    w,s=args
    try: return run_world(w,s)
    except Exception as exc: return {'id':w.get('id'),'family':w.get('family'),'subset':s,'error':f'{type(exc).__name__}:{exc}','A':{'status':'ERROR'},'B':{'status':'ERROR'},'C':{'status':'ERROR'},'D':{'status':'ERROR'},'E':{'status':'ERROR'}}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--jobs',type=int,default=4); ap.add_argument('--sets',default='historical150,fixed840,late_trigger')
    ap.add_argument('--fresh-ids',type=Path); args=ap.parse_args(); args.out.mkdir(parents=True,exist_ok=False)
    suites=worlds.suites(); sets={}
    wanted=args.sets.split(',')
    if 'historical150' in wanted: sets['historical150']=[w for s in ('fresh','repeat') for w in suites[s] if w['family'] in TARGET]
    if 'fixed840' in wanted: sets['fixed840']=[w for s in ('fresh','repeat') for w in suites[s]]
    if 'late_trigger' in wanted: sets['late_control']=late_trigger_worlds()
    if 'controls' in wanted:
        allw={w['id']:w for s in ('fresh','repeat') for w in suites[s]}
        import json as _j
        sets['controls']=[allw[i] for i in _j.loads(args.fresh_ids.read_text())] if args.fresh_ids else []
    if 'fresh_mixed' in wanted:
        allw={w['id']:w for s in ('fresh','repeat') for w in suites[s]}
        # fresh ids must be generated from frozen Phase33 generator and saved before run
        fresh_ids=json.loads(Path('reports/phase33-rule-selection/fresh_manifest.json').read_text())
        gen=phase33_fresh_worlds(fresh_ids['seed']); sets['fresh_mixed']=gen
    manifest={'schema':'phase33_manifest_v1','sets':{k:[w['id'] for w in v] for k,v in sets.items()}}
    (args.out/'manifest.json').write_text(json.dumps(manifest,indent=1)); summ={}
    for name,wlist in sets.items():
        t0=time.time(); rows=[]; tasks=[(w,name) for w in wlist]
        with mp.get_context('fork').Pool(args.jobs,maxtasksperchild=20) as pool:
            for r in pool.imap_unordered(_job,tasks,chunksize=1):
                rows.append(r)
                if len(rows)%20==0: print(name,len(rows),'/',len(tasks),round(time.time()-t0,1),flush=True)
        order={w['id']:i for i,w in enumerate(wlist)}; rows.sort(key=lambda r:order.get(r.get('id'),9999))
        (args.out/f'{name}.jsonl').write_text('\n'.join(json.dumps(r) for r in rows))
        summ[name]={'n':len(rows),'elapsed_s':round(time.time()-t0,2)}; print('DONE',name,summ[name],flush=True)
    (args.out/'run_summary.json').write_text(json.dumps(summ,indent=1))
def phase33_fresh_worlds(seed='phase33-fresh-mixed-v1'):
    from phase28.bench import worlds as _w
    cases=_w.gen(seed)
    return cases
if __name__=='__main__': main()
