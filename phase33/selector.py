"""Phase 33 black-box selector: information-per-action probes preserving B's planned probes,
unified-complexity revised ranking, and disagreement gate. No family/world labels enter."""
from __future__ import annotations
import hashlib, json, random, time
from collections import Counter, defaultdict
from math import log2
from phase27.tree import Tree, Empty
from phase28.probes import first as initial_probes
from phase32.discovery import (run_baseline_active, run_arm_b, build_pool, select_pool, rollout_model,
    _filter_pool, _fallback_probe, _route_score, _sample_histories, _path_missing, _candidate_pairs)
from phase32.compose import complexity as compose_complexity
from phase32.env import EvalEnv
LABELS=('a','b','c','d')
OVERRIDE_MARGIN=0.05
OVERRIDE_REL=0.10
MAX_SAMPLE=10

def normalized_complexity(desc):
    if isinstance(desc,(tuple,list)) and desc and desc[0]=='compose':
        _, inter, perm, n, k, b, c, _if, _ic = desc
        return inter + int(log2(max(1,n))) + int(log2(max(1,k))) + int(b>1) + int(c>1)
    from phase28.programs import complexity as old
    return old((None,None,desc))

def revised_rank(pool):
    return sorted(pool, key=lambda m: (normalized_complexity(m[0][2]), repr(m[0][2])))

def orig_rank(pool):
    return sorted(pool, key=lambda m: (complexity_orig(m[0][2]), repr(m[0][2])))

def complexity_orig(desc):
    if isinstance(desc,(tuple,list)) and desc and desc[0]=='compose':
        return compose_complexity(desc)
    from phase28.programs import complexity as old
    return old((None,None,desc))

def rollout_gate(pool, tapes):
    """Emit longest prefix where all surviving candidates agree at every step; stop on first disagreement."""
    if not pool: return [[],[]]
    models=[m for m,_ in pool]
    out_all=[]
    for tape in tapes:
        mems=[m[0] for m in models]; outs=[]
        for a in tape:
            vals=[]; new=[]; ok=True
            for m,mem in zip(models,mems):
                try: z=m[1](mem,a)
                except Exception: ok=False; break
                if z is None: ok=False; break
                nm,val=z
                if not isinstance(val,int) or not (0<=val<2**53): ok=False; break
                vals.append(val); new.append(nm)
            if not ok or not vals or any(v!=vals[0] for v in vals): break
            outs.append(vals[0]); mems=new
        out_all.append(outs)
    return out_all

_WORDS = ([(a,) for a in range(4)] + [(a,b) for a in range(4) for b in range(4)] +
          [(a,)*3 for a in range(4)] + [(a,)*4 for a in range(4)] + [(a,)*8 for a in range(4)] +
          [(0,1,0),(1,2,1),(2,3,2),(3,0,3)])
_PAIR_WORDS = [(a,) for a in range(4)] + [(a,a) for a in range(4)] + [(a,)*3 for a in range(4)] + [(a,)*4 for a in range(4)]

def _histories_for_probes(tree, rng):
    hs=list(tree.y); hs.sort(key=lambda h:(len(h),h))
    if not hs: return [()]
    picked=[]
    for h in [hs[0], hs[-1], hs[len(hs)//2]]:
        if h not in picked: picked.append(h)
    # add diverse recent/leaf histories
    leaves=[h for h in hs if not any(hh[:len(h)+1]==h+(a,) for a in range(4) for hh in tree.y)]
    for h in sorted(leaves,key=lambda h:(len(h),h))[-3:]:
        if h not in picked: picked.append(h)
    for _ in range(min(4,len(hs))):
        h=hs[rng.randrange(len(hs))]
        if h not in picked: picked.append(h)
    return picked[:5]

def _sample_entries(pool):
    if len(pool)<=MAX_SAMPLE: return list(pool)
    idxs=sorted(set([0,1,2] + [int(i*(len(pool)-1)/(MAX_SAMPLE-1)) for i in range(MAX_SAMPLE)] ))
    return [pool[i] for i in idxs[:MAX_SAMPLE]]

def _reference_signature(entry):
    model,states=entry; step=model[1]; st=states[0]; out=[]
    for w in [(0,),(1,),(2,),(3,),(0,0),(0,1),(1,2),(2,3)]:
        s=st; vals=[]
        for a in w:
            z=step(s,a)
            if z is None: vals.append(None); break
            s,y=z; vals.append(y)
        out.append(tuple(vals))
    return tuple(out)

def _probe_score(entries, classes, p, q, word):
    n_classes=len(set(classes))
    if n_classes<2: return 0.0
    by_sig=defaultdict(int)
    seen={}
    for (model,states),cls in zip(entries,classes):
        if cls in seen:
            sig=seen[cls]
        else:
            sp=_sim(model,states,tree_node_for(p,states),word) if False else None
        # compute per class once from first entry; states differ by node handled outside
    return None

def _sim_word(model, states, node, word):
    st=states[node]; outs=[]
    try:
        for a in word:
            z=model[1](st,a)
            if z is None: return None
            st,y=z; outs.append(y)
    except Exception: return None
    return tuple(outs)

def _probe_score_real(tree, sample_entries, ref_classes, p, q, word):
    # classes: approximate global behavior class per sampled entry by bounded reference signature
    uniq=set(ref_classes)
    if len(uniq)<2: return 0.0
    class_sig={}; class_node={}
    for (model,states),cls in zip(sample_entries,ref_classes):
        if cls in class_sig: continue
        sp=_sim_word(model,states,tree.node[p],word)
        sq=_sim_word(model,states,tree.node[q],word) if q!=p else sp
        class_sig[cls]=(sp,sq)
    groups=defaultdict(int)
    for sig in class_sig.values(): groups[sig]+=1
    total=len(class_sig)
    if total<2: return 0.0
    denom=total*(total-1)/2
    sep=denom-sum(c*(c-1)/2 for c in groups.values())
    return (sep/denom) if denom else 0.0

def _planned_probe(tree, plan, used, initial_edges):
    # plan: list of (history,action); mark already-observed/used edges
    for i,(h,a) in enumerate(plan):
        if used[i]: continue
        if h+(a,) in tree.y:
            used[i]=True; continue
        if h in tree.y:
            return (i,h,(a,))
    return None

def _execute_probe(tree, p, q, word):
    before=len(tree.edges)
    tree.get(tuple(p)+tuple(word))
    if q is not None and q!=p: tree.get(tuple(q)+tuple(word))
    return len(tree.edges)-before

def run_new_policy(world, tickfn=None):
    """Run Phase33 new probe policy with shared trace; returns pool/selected rankings/predictions."""
    t0=time.process_time()
    envA,resA,cpuA=run_baseline_active(world,tickfn=tickfn)
    # baseline plan from A trace: public histories/actions only
    hist=[()]*(len(envA.edges)+1); plan=[]
    for i,(p,u,y) in enumerate(envA.edges):
        hist[i+1]=hist[p]+(u,); plan.append((hist[p],u))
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
    prefix_pool,prefix_stats=build_pool(tree); pool=prefix_pool
    rng=random.Random(3333); used=[False]*len(plan); logs=[]; fallback=0; overrides=0; followed=0; skipped=0
    while tree.left()>0:
        before_edges=len(tree.edges); before_pool=len(pool); left=tree.left()
        planned=_planned_probe(tree,plan,used,initial_edges)
        planned_probe=None; planned_score=0.0
        sample=_sample_entries(pool) if pool else []
        ref_classes=[_reference_signature(e) for e in sample]
        if planned:
            pi,ph,pw=planned
            if _path_missing(tree,ph,pw) and len(_path_missing(tree,ph,pw))<=left:
                planned_probe=(ph,ph,pw)
                if sample: planned_score=_probe_score_real(tree,sample,ref_classes,ph,ph,pw)
        # candidate alternatives
        probes=[]; seen=set()
        # single-snapshot short sequences from saved snapshots
        for h in _histories_for_probes(tree,rng):
            for w in _WORDS:
                miss=_path_missing(tree,h,w)
                if 0<len(miss)<=left:
                    key=(h,h,w)
                    if key not in seen: seen.add(key); probes.append(key)
        # equal-visible-output history pairs
        groups=defaultdict(list)
        for h,o in tree.y.items(): groups[o].append(h)
        pairs=[]
        for o,hs in groups.items():
            if len(hs)>14:
                hs=sorted(hs,key=lambda h:(len(h),h)); hs=hs[:3]+hs[::max(1,len(hs)//8)][:6]+hs[-3:]
            for i in range(len(hs)):
                for j in range(i+1,len(hs)):
                    if hs[i]!=hs[j]: pairs.append((_route_score(hs[i],hs[j]),hs[i],hs[j]))
        pairs.sort(key=lambda z:(-z[0],len(z[1])+len(z[2]),repr(z[1]),repr(z[2])))
        for _,p,q in pairs[:4]:
            for w in _PAIR_WORDS:
                miss=_path_missing(tree,p,w)|_path_missing(tree,q,w)
                if 0<len(miss)<=left:
                    key=(p,q,w)
                    if key not in seen: seen.add(key); probes.append(key)
        best_alt=None; best_score=0.0; best_cost=0
        for p,q,w in probes:
            miss=_path_missing(tree,p,w) | (_path_missing(tree,q,w) if q!=p else set())
            cost=len(miss)
            if cost<=0 or cost>left: continue
            score=_probe_score_real(tree,sample,ref_classes,p,q,w) if sample else 0.0
            if score>0: score=score/cost
            # prefer cheaper on equal score
            if best_alt is None or score>best_score or (abs(score-best_score)<1e-12 and cost<best_cost):
                best_alt=(p,q,w); best_score=score; best_cost=cost
        chosen=None; override=False
        if planned_probe is not None:
            p_plan,q_plan,w_plan=planned_probe
            if best_alt is not None and best_score > planned_score + max(OVERRIDE_MARGIN, OVERRIDE_REL*planned_score):
                chosen=best_alt; override=True
            else:
                chosen=planned_probe
        elif best_alt is not None and best_score>0:
            chosen=best_alt; override=True
        else:
            choice=__import__('phase32.discovery',fromlist=['choose_probe']).choose_probe(tree,pool,rng,None)
            if choice and choice[0]=='probe':
                _,p,q,w,_=choice; chosen=(p,q,w); override=False
            elif choice and choice[0]=='fallback':
                fb=_fallback_probe(tree,rng)
                if fb is None: break
                p,w=fb; tree.get(p+w); fallback+=1
                new_edges=len(tree.edges)-before_edges; pool=_filter_pool(pool,tree,before_edges)
                logs.append({'kind':'fallback','new_edges':new_edges,'pool_before':before_pool,'pool_after':len(pool),'reason':choice[3],'override':False})
                continue
            else: break
        p,q,w=chosen
        if planned_probe is not None and not override:
            followed+=1
            # mark matched planned plan entry used even if not exact identical? match by p,w
            for i,(hh,aa) in enumerate(plan):
                if not used[i] and hh==p and aa==w[0] and len(w)==1:
                    used[i]=True; break
        elif planned_probe is not None and override:
            overrides+=1
            # discard the planned entry that was available
            for i,(hh,aa) in enumerate(plan):
                if not used[i] and hh==p_plan and aa==w_plan[0] and len(w_plan)==1:
                    used[i]=True; break
        new_edges=_execute_probe(tree,p,q,w)
        if new_edges<=0:
            # avoid no-progress loop; try fallback
            fb=_fallback_probe(tree,rng)
            if fb is None: break
            fp,fw=fb; tree.get(fp+fw); fallback+=1; new_edges=len(tree.edges)-before_edges
        pool=_filter_pool(pool,tree,before_edges)
        logs.append({'kind':'probe','history_p':list(p),'history_q':list(q),'word':list(w),'new_edges':new_edges,
                     'pool_before':before_pool,'pool_after':len(pool),'override':override,'followed_baseline':bool(planned_probe is not None and not override),
                     'planned': None if planned_probe is None else {'history':list(planned_probe[0]),'word':list(planned_probe[2])},
                     'planned_score':round(planned_score,5),'best_alt_score':round(best_score,5),
                     'chosen_score':round(planned_score if (planned_probe is not None and not override) else best_score,5)})
    initial_probe_actions=initial_edges; probe_actions=len(tree.edges)-initial_edges
    refit_flag=False; final_stats=prefix_stats
    if (not pool) or prefix_stats.get('truncated'):
        pool,final_stats=build_pool(tree); refit_flag=True
    tail_hash=hashlib.sha256(json.dumps(tree.edges,sort_keys=True).encode()).hexdigest()[:20]
    pool_hash=hashlib.sha256(repr([m[2] for m, _ in pool]).encode()).hexdigest()[:20]
    env.closed=True
    stats={'initial_probes_edges':initial_edges,'probe_actions':probe_actions,'fallback_probes':fallback,
           'followed_baseline_probes':followed,'overridden_planned_probes':overrides,'override_count':overrides,
           'probe_count':len(logs),'refit_on_final_evidence':refit_flag,'prefix_pool_size':len(prefix_pool),
           'final_pool_size':len(pool),'prefix_stats':prefix_stats,'final_stats':final_stats,
           'trace_hash':tail_hash,'pool_hash':pool_hash,'logs':logs}
    return {'envA':envA,'resultA':resA,'poolB':None,'treeB':None,'selectedB_orig':None,'predsB_orig':None,'cpuB':cpuA,
            'tree':tree,'pool':pool,'stats':stats,'cpu_total':round(time.process_time()-t0,4),'env':env}
