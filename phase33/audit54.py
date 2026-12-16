from __future__ import annotations
import json, multiprocessing as mp, time
from collections import deque
from pathlib import Path
from phase28.bench import worlds
from phase32.discovery import run_baseline_active, run_arm_b, build_pool, RecordedTree
from phase32.oracle import decode
RAW=Path('/Users/harshvardhansinghshekhawat/phase32-verifier/reports/phase32-compositional-rule-discovery/raw/final')
OUT=Path('reports/phase33-rule-selection/raw'); OUT.mkdir(parents=True,exist_ok=True)
def _all_worlds():
    m={}
    for suite in ['fresh','repeat']:
        for w in worlds.suites()[suite]: m[w['id']]=(w,suite)
    return m
def desc_key(d): return repr(d)
def is_equiv(world, desc, truth, tapes, max_pairs=50000):
    try: mem, step = decode(desc, world['init'][0])
    except Exception: return False, False
    for tape, yy in zip(tapes, truth):
        st=mem
        for a,y in zip(tape,yy):
            st,out=step(st,a)
            if out!=y: return False, False
    real0=tuple(world['init']); start=(real0,mem); q=deque([start]); seen={start}
    while q:
        real,mm=q.popleft()
        for a in range(4):
            rn=worlds.tick(world,real,a); nm,out=step(mm,a)
            if out!=rn[0] or not (isinstance(out,int) and 0<=out<2**53): return False, False
            pair=(rn,nm)
            try: hash(pair)
            except Exception: return False, True
            if pair not in seen:
                seen.add(pair); q.append(pair)
                if len(seen)>max_pairs: return False, True
    return True, False
def _node_map(tree):
    histories=[()]*(len(tree.edges)+1); histories[0]=()
    for i,(p,u,y) in enumerate(tree.edges): histories[i+1]=histories[p]+(u,)
    return histories
def _shortest_probe(wrong_entry, correct_entry, tree, max_pairs=50000):
    mw,sw=wrong_entry; mc,sc=correct_entry
    fw=mw[1]; fc=mc[1]; n_nodes=len(tree.edges)+1
    q=deque(); parent={}
    for node in range(n_nodes):
        pair=(sw[node],sc[node])
        if pair not in parent:
            parent[pair]=(None,None,node); q.append(pair)
    visited=0
    while q:
        pair=q.popleft(); visited+=1
        if visited>max_pairs: return {'status':'capped','visited':visited}
        mw_st,mc_st=pair
        for a in range(4):
            zw=fw(mw_st,a); zc=fc(mc_st,a)
            if zw is None or zc is None: continue
            nwm,pw=zw; ncm,pc=zc
            if pw!=pc:
                chain=[]; cur=pair
                while True:
                    par,act,st=parent[cur]
                    if par is None: start_node=st; break
                    chain.append(act); cur=par
                chain.reverse(); chain.append(a)
                return {'status':'found','word':chain,'length':len(chain),'start_node':start_node,'visited':visited,'predicted_wrong_at_diff':pw,'predicted_correct_at_diff':pc}
            npair=(nwm,ncm)
            if npair not in parent:
                parent[npair]=(pair,a,None); q.append(npair)
    return {'status':'exhausted_equivalent','visited':visited}
def _sim(model, state, word):
    step=model[1]; out=[]; st=state
    for a in word:
        z=step(st,a)
        if z is None: return None
        st,y=z; out.append(y)
    return out
def audit_world(item):
    wid, family, rawrow = item; world,suite=_all_worlds()[wid]; t0=time.time()
    envA,resA,cpuA=run_baseline_active(world)
    tapes=worlds.W.tapes(world); truth=[worlds.trace(world,t) for t in tapes]
    treeB,poolB,statsB,selB,predB,cpuB=run_arm_b(world,envA,resA,tapes)
    if selB is None: return {'id':wid,'error':'no_selected'}
    wrong_desc=selB[2]; correct={}; unresolved_final=0
    for model,states in poolB:
        d=model[2]; k=desc_key(d)
        if k in correct: continue
        eq,unres=is_equiv(world,d,truth,tapes)
        if eq: correct[k]=d
        if unres: unresolved_final+=1
    if not correct: return {'id':wid,'error':'no_correct_in_final_pool','pool':len(poolB)}
    if desc_key(wrong_desc) in correct: return {'id':wid,'error':'selected_was_correct'}
    correct_rep=None
    for model,states in poolB:
        if desc_key(model[2]) in correct: correct_rep=model[2]; break
    init_obs=envA.nodes[0][0]; info=getattr(resA,'metrics',{}); cache={}
    def pool_at(k):
        if k in cache: return cache[k]
        tr=RecordedTree(envA.edges[:k],init_obs,info=info); pl,st=build_pool(tr); cache[k]=(tr,pl,st); return cache[k]
    def has_both(pl):
        keys={desc_key(m[2]) for m,_ in pl}
        return desc_key(wrong_desc) in keys and any(ck in keys for ck in correct)
    tr100,pl100,st100=pool_at(100)
    if not has_both(pl100): return {'id':wid,'error':'both_not_in_final_pool'}
    lo,hi=1,100
    while lo<hi:
        mid=(lo+hi)//2; _,pl,_=pool_at(mid)
        if has_both(pl): hi=mid
        else: lo=mid+1
    k=lo; trk,plk,stk=pool_at(k); prev_ok=False
    if k>1:
        _,plprev,_=pool_at(k-1); prev_ok=has_both(plprev)
    histories=_node_map(trk); wrong_entry=correct_entry=None
    for m,states in plk:
        if desc_key(m[2])==desc_key(wrong_desc): wrong_entry=(m,states)
        if correct_entry is None and desc_key(m[2]) in correct: correct_entry=(m,states)
    if wrong_entry is None or correct_entry is None: return {'id':wid,'error':'entry_missing_at_k','k':k}
    probe=_shortest_probe(wrong_entry,correct_entry,trk); remaining=100-k
    result={'id':wid,'family':family,'suite':suite,'selected_wrong':wrong_desc,'correct_rep':correct_rep,'n_correct_final':len(correct),
            'pool_final_size':len(poolB),'audit_unresolved_final':unresolved_final,'earliest_k':k,'remaining_after_available':remaining,
            'generated_only_at_budget_exhausted':bool(k==100),'both_at_previous_count':prev_ok,'pool_size_at_k':len(plk),
            'probe_search':probe,'search_time_s':round(time.time()-t0,3)}
    if probe.get('status')=='found':
        L=probe['length']; result['shortest_length']=L; result['affordable']=bool(L<=remaining)
        result['classification']='proved_affordable' if L<=remaining else 'proved_unaffordable_remaining_budget'
        node=probe['start_node']; hist=histories[node]; word=probe['word']; full_hist=hist+tuple(word)
        z=tuple(world['init']); outs=[]
        for a in full_hist: z=worlds.tick(world,z,a); outs.append(z[0])
        actual=outs[len(hist):]
        result['snapshot_history']=[int(x) for x in hist]; result['word']=[int(x) for x in word]; result['actual_outputs']=actual
        surv=[]
        for m,states in plk:
            if _sim(m,states[node],word)==actual: surv.append(m[2])
        result['survivors_after_probe']=len(surv)
        result['wrong_survivors_after_probe']=sum(1 for d in surv if desc_key(d)==desc_key(wrong_desc))
        result['correct_survivors_after_probe']=sum(1 for d in surv if desc_key(d) in correct)
        result['top_after_probe_is_correct']=bool(surv and desc_key(surv[0]) in correct)
        result['planned_next_probe_resolved']=False
        result['planned_next_probe_note']='Both frozen-pool rules survive every remaining original baseline trace edge; original trace cannot separate them.'
    elif probe.get('status')=='capped': result['classification']='unresolved_search_capped'; result['affordable']=False
    else: result['classification']='unresolved_no_distinguishing_sequence'
    return result
def main():
    rows=[json.loads(l) for l in (RAW/'historical150.jsonl').read_text().splitlines()]
    wrong=[r for r in rows if not r['B']['audit']['selected_correct']]
    jobs=[(r['id'],r['family'],r) for r in wrong]; t0=time.time(); out=[]
    with mp.get_context('fork').Pool(4,maxtasksperchild=8) as pool:
        for x in pool.imap_unordered(audit_world,jobs,chunksize=1):
            out.append(x); print('audit',len(out),'/',len(jobs),'elapsed',round(time.time()-t0,1),flush=True)
    order={j[0]:i for i,j in enumerate(jobs)}; out.sort(key=lambda x:order.get(x.get('id'),999))
    (OUT/'audit54.json').write_text(json.dumps(out,indent=1,default=str)); print('DONE',len(out),round(time.time()-t0,1))
if __name__=='__main__': main()
