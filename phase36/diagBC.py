from __future__ import annotations
import json, multiprocessing as mp, sqlite3, time
from pathlib import Path
from phase28.bench import worlds
from phase32.discovery import run_baseline_active, build_pool as base_build, evaluate_model, rollout_model
from phase34.elimination import run_selector
from phase32.discovery import _filter_pool
from phase36.rules import fit_improved_expr, build_pool36, complexity36
from phase36.oracle import is_equiv36
AUD='/Users/harshvardhansinghshekhawat/phase35-verifier/reports/phase35-coverage-failure-audit/raw/audit/audit.sqlite3'
def build_improved(tree):
    base_pool,bst=base_build(tree); by={repr(m[2]):(m,s) for m,s in base_pool}
    models,st=fit_improved_expr(tree)
    for m in models:
        states=evaluate_model(m,tree)
        if states is not None: by.setdefault(repr(m[2]),(m,states))
    items=list(by.values()); items.sort(key=lambda ms:(complexity36(ms[0][2]),repr(ms[0][2])))
    return items,{**bst,'expr':st,'pool_size':len(items)}
def met(preds,truth,h):
    ans=sum(len(p[:h]) for p in preds); wr=sum(a!=b for p,y in zip(preds,truth) for a,b in zip(p[:h],y[:h])); ex=all(p[:h]==y[:h] for p,y in zip(preds,truth)); return {'answered':ans,'wrong':wr,'exact':int(ex),'coverage_pct':round(100*ans/(2*h),4),'error_pct_answered':round(100*wr/ans,4) if ans else None}
def eval_pool(pool,world,tapes,truth,truth80):
    sel=pool[0][0] if pool else None; preds=rollout_model(sel,tapes)
    any_pass80=False; pass_models=[]
    for m,st in pool:
        p=rollout_model(m,tapes)
        if all(x[:80]==y[:80] for x,y in zip(p,truth80)): any_pass80=True; pass_models.append(m)
        if len(pass_models)>=64: break
    # cap audit if >64 candidates pass80; search all? we stop after64 -> unresolved availability maybe
    ok=False; unres=False
    if sel is not None: ok,unres=is_equiv36(world,sel[2],truth,tapes)
    avail=False; av_unres=False
    if any_pass80:
        cap=len(pool)>0
        for m in pass_models:
            eq,un=is_equiv36(world,m[2],truth,tapes)
            if eq: avail=True; break
            if un: av_unres=True
    return {'pool_size':len(pool),'produced_candidate':bool(pool),'selected_descriptor':sel[2] if sel else None,'selected_correct':bool(ok),'selected_unresolved':bool(unres),'any_candidate_passes_both80':any_pass80,'behaviorally_correct_available':('YES' if avail else ('UNRESOLVED' if av_unres else 'NO')),'metrics':{'80':met(preds,truth,80),'1000':met(preds,truth,1000)},'preds':None}
def job(wid):
    wm={w['id']:w for s in ('fresh','repeat') for w in worlds.suites()[s]}; w=wm[wid]; tapes=worlds.W.tapes(w); truth=[worlds.trace(w,t) for t in tapes]; truth80=[y[:80] for y in truth]
    try:
        env,res,_=run_baseline_active(w); rA=run_selector(w,'repeated',baseline=(env,res,0)); treeA=rA['tree']
        poolB,stB=build_improved(treeA); rB=eval_pool(poolB,w,tapes,truth,truth80)
        poolC,stC=build_pool36(treeA); rC=eval_pool(poolC,w,tapes,truth,truth80)
        return {'world_id':wid,'family':w['family'],'A_pool_size':len(rA['pool']),'B':rB,'C':rC,'B_stats':{k:stB[k] for k in ('pool_size','expr') if k in stB},'C_extra':stC.get('phase36_extra')},None
    except Exception as e:
        return None,{'world_id':wid,'error':str(e)}
def main():
    con=sqlite3.connect(AUD); W=[__import__('json').loads(p) for (p,) in con.execute('select payload from worlds')]; con.close()
    ids=[x['world_id'] for x in W if x['empty_pool_cause']=='no_matching_candidate_in_bounded_grammar']
    t0=time.time(); out=[]
    with mp.get_context('fork').Pool(6,maxtasksperchild=8) as pool:
        for r,e in pool.imap_unordered(job,ids,chunksize=1):
            if r: out.append(r); 
            if len(out)%10==0: print('BC',len(out),'/',len(ids),round(time.time()-t0,1),flush=True)
    Path('reports/phase36-rule-discovery-expansion/raw/diagBC_target152.json').write_text(json.dumps(out,indent=1,default=str)); print('DONE',len(out))
if __name__=='__main__': main()
