from __future__ import annotations
import argparse, hashlib, json, multiprocessing as mp, time, traceback
from pathlib import Path
from phase28.bench import worlds
from phase32.discovery import run_baseline_active, run_arm_b, rollout_model
from phase33.audit54 import is_equiv, desc_key
from phase33.selector import rollout_gate
from phase34.elimination import run_selector, worlds_tapes
ARMS=('A','B_one','C_repeat','D_gate','H_hindsight')
def _dig(x): return hashlib.sha256(json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()[:20]
def _met(preds,truth,h):
    ans=sum(len(p[:h]) for p in preds); wr=sum(a!=b for p,y in zip(preds,truth) for a,b in zip(p[:h],y[:h])); ex=all(p[:h]==y[:h] for p,y in zip(preds,truth))
    return {'answered':ans,'wrong':wr,'exact':int(ex),'coverage_pct':round(100*ans/(2*h),4),'error_pct_answered':round(100*wr/ans,4) if ans else None}
def run_world(world,subset):
    rec={'id':world['id'],'family':world['family'],'subset':subset}
    from phase32.experiment import _late_pair_tick
    tickfn=_late_pair_tick if world.get('phase32_control') else None
    tapes=worlds_tapes(world)
    if tickfn is None: truth=[worlds.trace(world,t) for t in tapes]
    else:
        truth=[]
        for t in tapes:
            z=tuple(world['init']); ys=[]
            for a in t: z=tickfn(world,z,a); ys.append(z[0])
            truth.append(ys)
    rec['truth_digest']=_dig(truth)
    t0=time.process_time()
    try:
        envA,resA,cpuA=run_baseline_active(world,tickfn=tickfn)
        treeB,poolB,statsB,selA,predA,cpuB=run_arm_b(world,envA,resA,tapes,tickfn=tickfn)
        okA,_=is_equiv(world,selA[2] if selA else None,truth,tapes) if selA else (False,False)
        rec['A']={'status':'PROVISIONAL' if selA else 'UNKNOWN','selected_descriptor':selA[2] if selA else None,'selected_correct':bool(okA),'metrics':{'80':_met(predA,truth,80),'1000':_met(predA,truth,1000)},'actions':len(envA.edges),'cpu_s':round(cpuB,4),'pool_size':len(poolB),'pool_hash':_dig([repr(m[2]) for m,_ in poolB]),'evidence_digest':_dig(envA.edges)}
        # one-probe
        r1=run_selector(world,'one_probe',tickfn=tickfn,baseline=(envA,resA,cpuA)); sel1=r1['selected']
        ok1,_=is_equiv(world,sel1[2] if sel1 else None,truth,tapes) if sel1 else (False,False)
        rec['B_one']={'status':'PROVISIONAL' if sel1 else 'UNKNOWN','selected_descriptor':sel1[2] if sel1 else None,'selected_correct':bool(ok1),'metrics':{'80':_met(r1['preds'],truth,80),'1000':_met(r1['preds'],truth,1000)},'actions':len(r1['tree'].edges),'cpu_s':r1['stats']['cpu_s'],'pool_size':len(r1['pool']),'pool_hash':r1['stats']['pool_hash'],'trace_hash':r1['stats']['trace_hash'],'stats':r1['stats'],'logs':r1['logs']}
        # repeated
        r2=run_selector(world,'repeated',tickfn=tickfn,baseline=(envA,resA,cpuA)); sel2=r2['selected']
        ok2,_=is_equiv(world,sel2[2] if sel2 else None,truth,tapes) if sel2 else (False,False)
        gate=rollout_gate(r2['pool'],tapes)
        rec['C_repeat']={'status':'PROVISIONAL' if sel2 else 'UNKNOWN','selected_descriptor':sel2[2] if sel2 else None,'selected_correct':bool(ok2),'metrics':{'80':_met(r2['preds'],truth,80),'1000':_met(r2['preds'],truth,1000)},'actions':len(r2['tree'].edges),'cpu_s':r2['stats']['cpu_s'],'pool_size':len(r2['pool']),'pool_hash':r2['stats']['pool_hash'],'trace_hash':r2['stats']['trace_hash'],'stats':r2['stats'],'logs':r2['logs']}
        rec['D_gate']={'status':'PROVISIONAL' if r2['pool'] else 'UNKNOWN','selected_descriptor':sel2[2] if sel2 else None,'selected_correct':bool(ok2),'metrics':{'80':_met(gate,truth,80),'1000':_met(gate,truth,1000)},'actions':len(r2['tree'].edges),'cpu_s':r2['stats']['cpu_s'],'pool_size':len(r2['pool']),'pool_hash':r2['stats']['pool_hash'],'trace_hash':r2['stats']['trace_hash'],'stats':r2['stats'],'logs':r2['logs'],'abstained80':_met(gate,truth,80)['answered']<160}
        # hindsight
        rh=run_selector(world,'hindsight',tickfn=tickfn,baseline=(envA,resA,cpuA)); selh=rh['selected']
        okh,_=is_equiv(world,selh[2] if selh else None,truth,tapes) if selh else (False,False)
        rec['H_hindsight']={'status':'PROVISIONAL' if selh else 'UNKNOWN','selected_descriptor':selh[2] if selh else None,'selected_correct':bool(okh),'metrics':{'80':_met(rh['preds'],truth,80),'1000':_met(rh['preds'],truth,1000)},'actions':len(rh['tree'].edges),'cpu_s':rh['stats']['cpu_s'],'pool_size':len(rh['pool']),'pool_hash':rh['stats']['pool_hash'],'trace_hash':rh['stats']['trace_hash'],'stats':rh['stats'],'logs':rh['logs']}
    except Exception as exc:
        tb=traceback.format_exc()[-1500:]
        for a in ARMS: rec[a]={'status':'ERROR','error':f'{type(exc).__name__}:{exc}','trace':tb,'actions':0,'cpu_s':0,'selected_correct':False,'metrics':{'80':_met([[],[]],truth,80),'1000':_met([[],[]],truth,1000)}}
    return rec
def _job(args):
    w,s=args
    try: return run_world(w,s)
    except Exception as exc: return {'id':w.get('id'),'family':w.get('family'),'subset':s,'error':str(exc),**{a:{'status':'ERROR'} for a in ARMS}}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--jobs',type=int,default=4); ap.add_argument('--set',default='historical150')
    args=ap.parse_args(); args.out.mkdir(parents=True,exist_ok=False)
    suites=worlds.suites(); TARGET=('cooldown_latch','delay_window','alternate_bounds')
    if args.set=='historical150': wlist=[w for s in ('fresh','repeat') for w in suites[s] if w['family'] in TARGET]
    elif args.set=='fixed840': wlist=[w for s in ('fresh','repeat') for w in suites[s]]
    elif args.set=='fresh_mixed':
        fm=json.loads(Path('reports/phase34-sequential-elimination/fresh_manifest.json').read_text()); wlist=fm['worlds']
    elif args.set=='late_control':
        from phase32.experiment import late_trigger_worlds; wlist=late_trigger_worlds()
    else: wlist=[]
    t0=time.time(); rows=[]
    (args.out/'manifest.json').write_text(json.dumps({'schema':'phase34_manifest_v1','set':args.set,'ids':[w['id'] for w in wlist]},indent=1))
    stream=(args.out/f'{args.set}.jsonl').open('w')
    with mp.get_context('fork').Pool(args.jobs,maxtasksperchild=10) as pool:
        for r in pool.imap_unordered(_job,[(w,args.set) for w in wlist],chunksize=1):
            rows.append(r); stream.write(json.dumps(r)+'\n'); stream.flush()
            if len(rows)%10==0: print(args.set,len(rows),'/',len(wlist),round(time.time()-t0,1),flush=True)
    stream.close()
    order={w['id']:i for i,w in enumerate(wlist)}; rows.sort(key=lambda r:order.get(r.get('id'),9999))
    (args.out/f'{args.set}.jsonl').write_text('\n'.join(json.dumps(r) for r in rows)); print('DONE',len(rows),round(time.time()-t0,1))
if __name__=='__main__': main()
