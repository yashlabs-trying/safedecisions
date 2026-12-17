"""Phase34 live sequential elimination: exact pair-state BFS witnesses, worst-case split score, budgeted snapshots."""
from __future__ import annotations
import hashlib, json, random, time
from collections import Counter, defaultdict, deque
from phase27.tree import Tree, Empty
from phase28.probes import first as initial_probes
from phase32.discovery import (run_baseline_active, build_pool, _filter_pool, rollout_model, select_pool,
    _fallback_probe, _path_missing)
from phase32.env import EvalEnv
from phase33.audit54 import is_equiv
from phase28.bench import worlds
LABELS=('a','b','c','d')
BFS_STATE_CAP=20000
BFS_TIME_CAP=0.12
MAX_PAIR_BFS=48
MAX_SCORE_CLASSES=32

def _desc_key(m): return repr(m[2])

def equivalent(m1,m2, cap=BFS_STATE_CAP, tlim=0.10):
    """Product-state BFS equivalence proof over all action sequences from reset. Returns True/False/None(capped)."""
    try:
        start=(m1[0],m2[0]); q=deque([start]); seen={start}; t0=time.perf_counter()
        while q:
            a,b=q.popleft()
            if len(seen)>cap or time.perf_counter()-t0>tlim: return None
            for act in range(4):
                z1=m1[1](a,act); z2=m2[1](b,act)
                if z1 is None or z2 is None: return False
                na,oa=z1; nb,ob=z2
                if oa!=ob: return False
                pair=(na,nb)
                if pair not in seen:
                    seen.add(pair); q.append(pair)
        return True
    except Exception:
        return False

def collapse_classes(pool, log=None):
    """Deduplicate identical descriptors, then prove equivalence pairwise when pool size small.
    Unproved pairs/caps are recorded and never merged silently."""
    bydesc={}
    for model,states in pool: bydesc.setdefault(_desc_key(model),(model,states))
    items=list(bydesc.values())
    classes=[]; cap_hits=0; not_proved=0; mode='proved_pair_bfs'
    if len(items)>40:
        mode='identity_only_pool_cap'
        classes=[[m,s,1] for m,s in items]
    else:
        used=[False]*len(items)
        for i,(m,s) in enumerate(items):
            if used[i]: continue
            members=1; used[i]=True
            for j in range(i+1,len(items)):
                if used[j]: continue
                eq=equivalent(m,items[j][0])
                if eq is True: used[j]=True; members+=1
                elif eq is None: cap_hits+=1; not_proved+=1
            classes.append([m,s,members])
    if log is not None:
        log['equivalence_mode']=mode; log['equivalence_cap_pairs']=cap_hits; log['equivalence_unproved_pairs']=not_proved
        log['classes']=len(classes); log['unique_descriptors']=len(items)
    return classes

def _pred_seq(model,states,node,word):
    st=states[node]; out=[]
    try:
        for act in word:
            z=model[1](st,act)
            if z is None: return None
            st,y=z; out.append(y)
    except Exception: return None
    return tuple(out)

def pair_witness(m1,s1,m2,s2,tree,left):
    """Multi-source BFS over snapshot state-pairs; returns shortest observable-output witness."""
    q=deque(); parent={}
    nodes=sorted(tree.node.values())
    for node in nodes:
        pair=(s1[node],s2[node])
        if pair not in parent:
            parent[pair]=(None,None,node); q.append(pair)
    visited=0; t0=time.perf_counter()
    while q:
        pair=q.popleft(); visited+=1
        if visited>BFS_STATE_CAP: return {'status':'capped','visited':visited}
        if time.perf_counter()-t0>BFS_TIME_CAP: return {'status':'timeout','visited':visited}
        a,b=pair
        for act in range(4):
            z1=m1[1](a,act); z2=m2[1](b,act)
            if z1 is None or z2 is None: continue
            na,oa=z1; nb,ob=z2
            if oa!=ob:
                chain=[]; cur=pair
                while True:
                    par,pa,st=parent[cur]
                    if par is None: start_node=st; break
                    chain.append(pa); cur=par
                chain.reverse(); chain.append(act)
                hist=None
                for h,n in tree.node.items():
                    if n==start_node: hist=h; break
                if hist is None: return {'status':'start_missing','visited':visited}
                return {'status':'found','word':tuple(chain),'history':hist,'visited':visited,'length':len(chain)}
            pair2=(na,nb)
            if pair2 not in parent:
                parent[pair2]=(pair,act,None); q.append(pair2)
    return {'status':'exhausted_equivalent','visited':visited}

def generate_experiments(tree,classes,left,log):
    """Pair-BFS witnesses for sampled behavior-class pairs, reused across all snapshots/pool."""
    g={'bfs_found':0,'bfs_capped':0,'bfs_timeouts':0,'bfs_exhausted':0,'pairs_total':0,'pairs searched':0,'unaffordable_witnesses':0,'witnesses_reused':0,'class_score_cap':False}
    reps=[c[0] for c in classes]; states=[c[1] for c in classes]; n=len(classes)
    pairs_total=n*(n-1)//2; g['pairs_total']=pairs_total
    pair_list=[]
    if pairs_total<=MAX_PAIR_BFS:
        for i in range(n):
            for j in range(i+1,n): pair_list.append((i,j))
    else:
        rng=random.Random(3434)
        pair_list.append((0,1)); pair_list.append((0,n-1))
        for _ in range(MAX_PAIR_BFS-2):
            i=rng.randrange(n); j=rng.randrange(n)
            if i!=j: pair_list.append(tuple(sorted((i,j))))
        pair_list=list(dict.fromkeys(pair_list))[:MAX_PAIR_BFS]
    g['pairs searched']=len(pair_list)
    words={}
    for i,j in pair_list:
        res=pair_witness(reps[i],states[i],reps[j],states[j],tree,left)
        if res['status']=='found': g['bfs_found']+=1; words.setdefault(res['word'],set()).add(res['history'])
        elif res['status']=='capped': g['bfs_capped']+=1
        elif res['status']=='timeout': g['bfs_timeouts']+=1
        else: g['bfs_exhausted']+=1
    # Reuse each discovered word from every available snapshot (setup cost via missing edges).
    exps={}
    for word,start_hists in words.items():
        for h,node in tree.node.items():
            if len(h)+len(word)>100: continue
            miss=_path_missing(tree,h,word); cost=len(miss)
            if cost<=0: continue
            if cost>left: g['unaffordable_witnesses']+=1; continue
            key=(h,word)
            if key not in exps:
                exps[key]={'history':h,'word':word,'node':node,'cost':cost,'source':'pair_bfs'}
                if h not in start_hists: g['witnesses_reused']+=1
    # score against entire pool/classes (bounded sample if huge, recorded approximation)
    scored=[]
    if n>MAX_SCORE_CLASSES:
        idxs=sorted(set([0,1,2]+[int(i*(n-1)/(MAX_SCORE_CLASSES-1)) for i in range(MAX_SCORE_CLASSES)]))[:MAX_SCORE_CLASSES]
        g['class_score_cap']=True
    else: idxs=list(range(n))
    g['scored_classes']=len(idxs); g['approx_grouping']='proved_equiv_classes' if n<=40 else 'identity_only_classes'
    for key,e in exps.items():
        node=e['node']; word=e['word']
        seqs=[]
        for k in idxs:
            seq=_pred_seq(reps[k],states[k],node,word)
            if seq is None: seq=('ERR',)
            seqs.append(seq)
        groups=Counter(seqs)
        if len(groups)<2: continue
        score=(len(seqs)-max(groups.values()))/e['cost']
        e=dict(e); e['score']=score; e['n_classes_scored']=len(seqs); e['n_groups']=len(groups); e['largest_group']=max(groups.values())
        e['group_sizes']=sorted(groups.values(),reverse=True); scored.append(e)
    scored.sort(key=lambda e:(-e['score'],e['cost'],repr(e['history']),e['word']))
    g['experiments_scored']=len(scored)
    if log is not None: log.update(g)
    return scored,g

def choose_hindsight(experiments,classes,world,tapes,truth,left,log):
    """Privileged diagnostic: knows true behavioral-correct labels of current surviving classes.
    Same experiments/snapshots/costs/budget; chooses probe maximizing true wrong-class elimination/cost."""
    # correctness labels lazily for class representatives (bounded cap)
    labels=[]
    for rep,states,members in classes:
        eq,unres=is_equiv(world,rep[2],truth,tapes)
        labels.append(bool(eq))
    n_correct=sum(labels); total_wrong=len(labels)-n_correct
    log['hindsight_classes']=len(labels); log['hindsight_correct_classes']=n_correct
    if n_correct==0 or total_wrong==0: return None,{'reason':'no_correct_or_no_wrong_labels','n_correct':n_correct}
    reps=[c[0] for c in classes]; states=[c[1] for c in classes]
    best=None; best_score=0.0; info={}
    for e in experiments:
        node=e['node']; seqs=[]
        for rep,st in zip(reps,states):
            s=_pred_seq(rep,st,node,e['word'])
            if s is None: s=('ERR',)
            seqs.append(s)
        # all correct classes must predict the actual output sequence (same behavior); group containing correct
        correct_seqs={seqs[i] for i in range(len(seqs)) if labels[i]}
        # choose the group containing correct output; if multiple correct seqs (should not happen) pessimistic min elimination
        worst_elim=None
        for cs in correct_seqs:
            grp=[i for i,s in enumerate(seqs) if s==cs]
            wrong_remaining=sum(1 for i in grp if not labels[i])
            elim=total_wrong-wrong_remaining
            worst_elim=elim if worst_elim is None else min(worst_elim,elim)
        if worst_elim is None or worst_elim<=0: continue
        hs=worst_elim/e['cost']
        if best is None or hs>best_score or (abs(hs-best_score)<1e-12 and e['cost']<best['cost']):
            best=e; best_score=hs; info={'worst_wrong_eliminated':worst_elim,'hindsight_score':hs,'n_correct':n_correct,'total_wrong':total_wrong}
    if best is not None: info['hindsight_score']=best_score
    return best,info

def _tree_plan(envA):
    hist=[()]*(len(envA.edges)+1); plan=[]
    for i,(p,u,y) in enumerate(envA.edges):
        hist[i+1]=hist[p]+(u,); plan.append((hist[p],u))
    return plan

def run_selector(world, mode='repeated', tickfn=None, baseline=None):
    """Live loop with frozen Phase32 B grammar/pool/ranking. Modes repeated, one_probe, hindsight."""
    t0=time.process_time()
    if baseline is None:
        envA,resA,cpuA=run_baseline_active(world,tickfn=tickfn)
    else: envA,resA,cpuA=baseline
    plan=_tree_plan(envA)
    tapes=worlds.W.tapes(world)
    if tickfn is None: truth=[worlds.trace(world,t) for t in tapes]
    else:
        truth=[]
        for t in tapes:
            z=tuple(world['init']); ys=[]
            for a in t: z=tickfn(world,z,a); ys.append(z[0])
            truth.append(ys)
    env=EvalEnv(world,tickfn)
    handles=[env.initial()]; observations=[env.observe_state(handles[0])[0]]
    def query(parent,action):
        label=env.labels()[action]; h,ok=env.try_step(handles[parent],label)
        if not ok: raise RuntimeError('rejected_action')
        y=env.observe_state(h)[0]; handles.append(h); observations.append(y); return y
    tree=Tree(observations[0],query,100); tree.info={}
    try: initial_probes(tree)
    except Empty: pass
    initial_edges=len(tree.edges)
    pool,prefix_stats=build_pool(tree); refit=False
    used=[False]*len(plan); logs=[]; exp_done=0; trigger_rounds=0; live_probe_actions=0; baseline_actions=0; fallback=0
    while tree.left()>0:
        left=tree.left(); before_edges=len(tree.edges); before_pool=len(pool)
        trigger = len(pool)>1 and (mode!='one_probe' or exp_done<1)
        chosen=None; exp_log=None; experiments=[]
        if trigger:
            c_log={}; classes=collapse_classes(pool,c_log)
            # trigger requires multiple behavior classes
            if len(classes)>1:
                experiments,g=generate_experiments(tree,classes,left,{})
                g['classes']=len(classes); g['equivalence_mode']=c_log.get('equivalence_mode'); g['equivalence_cap_pairs']=c_log.get('equivalence_cap_pairs',0); g['equivalence_unproved_pairs']=c_log.get('equivalence_unproved_pairs',0)
                trigger_rounds+=1
                if mode=='hindsight':
                    ch,info=choose_hindsight(experiments,classes,world,tapes,truth,left,{})
                    g.update(info)
                    if ch is None and experiments: chosen=experiments[0]; g['hindsight_fallback_live_score']=True
                    else: chosen=ch
                else:
                    if experiments: chosen=experiments[0]
                if chosen is not None:
                    exp_log={'kind':'live_experiment','mode':mode,'history':list(chosen['history']),'word':list(chosen['word']),'estimated_cost':chosen['cost'],'score':round(chosen['score'],6),'groups':chosen.get('group_sizes'),'search':g}
        if chosen is not None:
            p=chosen['history']; word=chosen['word']; before=len(tree.edges)
            # record predictions before execution for all scored/available classes
            pred_records={}
            for m,st in pool[:MAX_SCORE_CLASSES]:
                if p in tree.node:
                    pred_records[_desc_key(m)]=list(_pred_seq(m,st,tree.node[p],tuple(word)) or [])
            tree.get(tuple(p)+tuple(word))
            new_edges=len(tree.edges)-before; live_probe_actions+=new_edges
            # actual output sequence along word using observed tree outputs
            actual=[]
            for i in range(1,len(word)+1):
                hh=tuple(p)+tuple(word[:i]); actual.append(tree.y[hh])
            pool=_filter_pool(pool,tree,before_edges)
            exp_log['new_edges']=new_edges; exp_log['pool_before']=before_pool; exp_log['pool_after']=len(pool)
            exp_log['predictions_before_digest']=hashlib.sha256(json.dumps(pred_records,sort_keys=True).encode()).hexdigest()[:16]
            exp_log['actual_outputs']=actual; exp_log['trigger_round']=trigger_rounds
            logs.append(exp_log); exp_done+=1
            continue
        # baseline continuation planned next probe whose parent exists
        planned=None
        for i,(h,a) in enumerate(plan):
            if used[i]: continue
            if h+(a,) in tree.y: used[i]=True; continue
            if h in tree.y: planned=(i,h,(a,)); break
        if planned is not None:
            pi,h,w=planned; used[pi]=True; before=len(tree.edges)
            tree.get(h+w); new=len(tree.edges)-before; baseline_actions+=new
            pool=_filter_pool(pool,tree,before_edges)
            logs.append({'kind':'baseline_continuation','history':list(h),'word':list(w),'new_edges':new,'pool_before':before_pool,'pool_after':len(pool)})
        else:
            fb=_fallback_probe(tree,random.Random(3434)); 
            if fb is None: break
            h,w=fb; before=len(tree.edges); tree.get(h+w); new=len(tree.edges)-before; fallback+=1; baseline_actions+=new
            pool=_filter_pool(pool,tree,before_edges)
            logs.append({'kind':'fallback','history':list(h),'word':list(w),'new_edges':new,'pool_before':before_pool,'pool_after':len(pool)})
    if (not pool) or prefix_stats.get('truncated'):
        pool,final_stats=build_pool(tree); refit=True
    else: final_stats=prefix_stats
    selected=select_pool(pool)
    preds=rollout_model(selected,tapes)
    stats={'mode':mode,'initial_edges':initial_edges,'probe_actions':live_probe_actions,'baseline_continuation_actions':baseline_actions,
           'fallback_edges':fallback,'experiments_executed':exp_done,'trigger_rounds':trigger_rounds,'refit_final':refit,
           'pool_size':len(pool),'prefix_pool_size':len(pool),'prefix_stats':prefix_stats,'trace_hash':hashlib.sha256(json.dumps(tree.edges).encode()).hexdigest()[:20],
           'pool_hash':hashlib.sha256(repr([_desc_key(m) for m,_ in pool]).encode()).hexdigest()[:20],
           'actions':len(tree.edges),'cpu_s':round(time.process_time()-t0,4)}
    env.closed=True
    return {'tree':tree,'pool':pool,'selected':selected,'preds':preds,'stats':stats,'logs':logs,'envA':envA,'resA':resA,'baseline_cpu':cpuA}

def worlds_tapes(world):
    from phase28.bench import worlds
    return worlds.W.tapes(world)
