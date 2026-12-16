"""AAMI: fixed-candidate active adversarial model identification utilities (Phase26 experimental)."""
from __future__ import annotations
import itertools, math, random, time
from collections import deque
from phase26.dual_common import obs_trace, real_trace

def model_complexity(model):
    try:
        j=model.to_rule_json()
        txt=len(str(j.get('actions',{})))
        n_vars=len(j.get('variables',[]))
        n_actions=len(j.get('actions',{}))
        return n_vars + 0.01*n_actions + txt/1000.0
    except Exception:
        return 1e9

def behavior_signature(model, labels, n_obs, prefix=()):
    seqs=[tuple(prefix)+(a,) for a in labels]+[tuple(prefix)+(a,a) for a in labels]
    return tuple(obs_trace(model,s,n_obs) for s in seqs)

def dedup_population(models, labels, n_obs):
    seen={}; out=[]
    for i,m in enumerate(models):
        sig=behavior_signature(m,labels,n_obs)
        if sig not in seen:
            seen[sig]=i; out.append(m)
    return out

def find_disagreement(models, labels, n_obs, max_len=6, max_nodes=1600, time_limit=0.4):
    """BFS by action-sequence length from initial states; return shortest observable disagreement sequence and traces."""
    t0=time.perf_counter(); nodes=0; seen=set()
    if len(models)<2: return None, None, {"nodes":0,"found":False,"reason":"single_model"}
    for L in range(1,max_len+1):
        for seq in itertools.product(labels, repeat=L):
            nodes+=1
            if nodes>max_nodes or time.perf_counter()-t0>time_limit:
                return None, None, {"nodes":nodes,"found":False,"reason":"search_truncated","max_len":max_len}
            traces=[obs_trace(m,seq,n_obs) for m in models]
            if any(x is None for x in traces): continue
            if len(set(traces))>1:
                return list(seq), traces, {"nodes":nodes,"found":True,"shortest_len":L,"elapsed":round(time.perf_counter()-t0,5)}
    return None, None, {"nodes":nodes,"found":False,"reason":"no_disagreement_within_bound","max_len":max_len,"elapsed":round(time.perf_counter()-t0,5)}

def execute_experiment(world, seq, n_obs, budget):
    if len(seq)>budget: return None,0,1
    trace=real_trace(world,seq,n_obs)
    return trace, len(seq), 1

def select_static(models, method, eid, budget):
    if not models: return None
    if method=='random':
        rng=random.Random(hash((eid,budget)) & 0xffffffff) if False else random.Random(eid+str(budget))
        return rng.randrange(len(models))
    if method in ('simplest','existing_validation','original_fallback'):
        return min(range(len(models)), key=lambda i:(model_complexity(models[i]), i))
    return 0

def run_selector(method, models, labels, n_obs, world, eid, budget, cache, seed_idx=0, **kw):
    """Return dict selected_idx or None, actions, resets, experiments, trace entries."""
    t0=time.perf_counter(); actions=0; resets=0; experiments=0; log=[]
    if not models: return {"selected":None,"actions":0,"resets":0,"experiments":0,"log":[{"event":"no_candidates"}],"elapsed":0.0}
    if method in ('random','simplest','existing_validation'):
        idx=select_static(models,method,eid,budget)
        return {"selected":idx,"actions":0,"resets":0,"experiments":0,"log":[{"event":"static_choice","method":method,"index":idx}],"elapsed":round(time.perf_counter()-t0,5)}
    if method=='original':
        return {"selected":0,"actions":0,"resets":0,"experiments":0,"log":[{"event":"original_selector_placeholder"}],"elapsed":round(time.perf_counter()-t0,5)}
    # active methods need disagreement sequence (cached per env)
    key=("dis",eid); seq,traces,info=cache.get(key,(None,None,None))
    if seq is None and key not in cache:
        seq,traces,info=find_disagreement(models,labels,n_obs,max_len=kw.get('max_len',6),max_nodes=kw.get('max_nodes',1600))
        cache[key]=(seq,traces,info)
    log.append({"event":"disagreement_search",**(info or {})})
    if method=='collision':
        ckey=("collision",eid); col=cache.get(ckey)
        if ckey not in cache:
            col=find_collision_experiment(models,labels,n_obs,max_pref=kw.get('max_pref',2),max_suffix=kw.get('max_suffix',4),time_limit=kw.get('collision_time',0.25))
            cache[ckey]=col
        if col is not None:
            p1,p2,suf,ctr=col
            total=len(p1)+len(p2)+2*len(suf)
            log.append({"event":"collision_found","p1":list(p1),"p2":list(p2),"suffix":list(suf),"cost":total})
            if total<=budget:
                # execute p1+suf and p2+suf from reset
                for pi,prefix in enumerate((p1,p2)):
                    seqfull=list(prefix)+list(suf); w=world; tr=real_trace(w,seqfull,n_obs); actions+=len(seqfull); resets+=1; experiments+=1
                    preds=[obs_trace(m,seqfull,n_obs) for m in models]
                    surv=[i for i,pr in enumerate(preds) if pr==tr]
                    log.append({"event":"collision_experiment","prefix":list(prefix),"suffix":list(suf),"survivors":surv,"cost":len(seqfull)})
                    if len(surv)==1:
                        return {"selected":surv[0],"actions":actions,"resets":resets,"experiments":experiments,"log":log,"elapsed":round(time.perf_counter()-t0,5)}
                    if len(surv)==0:
                        return {"selected":None,"actions":actions,"resets":resets,"experiments":experiments,"log":log+[{"event":"all_eliminated"}],"elapsed":round(time.perf_counter()-t0,5)}
                # after collision, if no resolution fallback below
            else:
                log.append({"event":"collision_over_budget","cost":total,"budget":budget})
        # fallback to pairwise if available
    if seq is None:
        # bounded-equivalent: no observable disagreement found within search bound; use static fallback
        idx=select_static(models,'simplest',eid,budget)
        log.append({"event":"bounded_equivalent_fallback","index":idx})
        return {"selected":idx,"actions":0,"resets":0,"experiments":0,"log":log,"elapsed":round(time.perf_counter()-t0,5)}
    L=len(seq)
    if method=='reachability' or method=='aami':
        # adaptive stepwise execution, stop as soon as evidence identifies one candidate
        w=world; real_rows=[]; surv=list(range(len(models))); used=0
        for step,lab in enumerate(seq):
            if used+1>budget: break
            actual_one=real_trace(w,[lab],n_obs)  # NOTE: real_trace starts from initial; need sequential world state
            # use a persistent world-state helper below instead
            break
        # sequential execution from initial using one world step at a time
        w=world; st=tuple(w.initial()); real_rows=[]; surv=list(range(len(models))); used=0
        for step,lab in enumerate(seq):
            if used+1>budget: break
            ns,ok=w.try_step(st,lab)
            if ok: st=tuple(ns)
            row=(bool(ok),tuple(w.observe_state(st)),w.reward(st),bool(w.terminated(st)),tuple(bool(x) for x in w.invariants(st)))
            real_rows.append(row); used+=1
            # candidate trace prefix
            surv=[i for i in surv if obs_trace(models[i],seq[:step+1],n_obs)==tuple(real_rows)]
            if len(surv)==1:
                actions+=used; resets+=1; experiments+=1
                log.append({"event":"adaptive_elimination","used_actions":used,"seq":seq[:step+1],"survivors":surv})
                return {"selected":surv[0],"actions":actions,"resets":resets,"experiments":experiments,"log":log,"elapsed":round(time.perf_counter()-t0,5)}
            if len(surv)==0:
                actions+=used; resets+=1; experiments+=1
                log.append({"event":"all_eliminated_at_step","used_actions":used,"seq":seq[:step+1]})
                return {"selected":None,"actions":actions,"resets":resets,"experiments":experiments,"log":log,"elapsed":round(time.perf_counter()-t0,5)}
        actions+=used
        if used>0: resets+=1; experiments+=1
        if len(surv)==1: return {"selected":surv[0],"actions":actions,"resets":resets,"experiments":experiments,"log":log,"elapsed":round(time.perf_counter()-t0,5)}
        if used>0 and len(surv)==0: return {"selected":None,"actions":actions,"resets":resets,"experiments":experiments,"log":log,"elapsed":round(time.perf_counter()-t0,5)}
        log.append({"event":"insufficient_budget","need":L,"budget":budget,"survivors":surv})
        return {"selected":None,"actions":actions,"resets":resets,"experiments":experiments,"log":log,"elapsed":round(time.perf_counter()-t0,5)}
    # pairwise/qbc full-sequence execution
    if L>budget:
        log.append({"event":"insufficient_budget","need":L,"budget":budget}); return {"selected":None,"actions":0,"resets":0,"experiments":0,"log":log,"elapsed":round(time.perf_counter()-t0,5)}
    tr=real_trace(world,seq,n_obs); actions=L; resets=1; experiments=1
    preds=[obs_trace(m,seq,n_obs) for m in models]
    surv=[i for i,pr in enumerate(preds) if pr==tr]
    log.append({"event":"pairwise_experiment","seq":seq,"survivors":surv,"cost":L})
    if len(surv)==1: sel=surv[0]
    elif len(surv)==0: sel=None
    else:
        # should not occur for a distinguishing sequence; fallback simplest
        sel=select_static([models[i] for i in surv],'simplest',eid,budget) if surv else None
        if sel is not None: sel=surv[sel]
    return {"selected":sel,"actions":actions,"resets":resets,"experiments":experiments,"log":log,"elapsed":round(time.perf_counter()-t0,5)}

def find_collision_experiment(models, labels, n_obs, max_pref=2, max_suffix=4, time_limit=0.3):
    """Bounded collision-prefix + distinguishing-suffix search on candidate models.
    Find distinct prefixes with same observed endpoint but different predicted futures under a suffix."""
    t0=time.perf_counter(); prefixes=[]
    for L in range(1,max_pref+1):
        for p in itertools.product(labels,repeat=L):
            prefixes.append(tuple(p))
    # compute per-model trace and final state
    def final(model, p):
        st=tuple(model.initial); obs=[]
        for lab in p:
            try: out=model.step(tuple(st),lab)
            except Exception: return None
            if out.accepted: st=tuple(out.state)
            obs.append(tuple(st[:n_obs]))
        return tuple(obs[-1]) if obs else tuple(st[:n_obs]), st
    # group prefixes by observed endpoint per model (use model0 collisions; need observable collision in all models ideally)
    buckets={}
    for p in prefixes:
        sigs=[]
        ok=True
        for m in models:
            r=final(m,p)
            if r is None: ok=False; break
            sigs.append(r[0])
        if not ok: continue
        key=tuple(sigs)
        buckets.setdefault(key,[]).append(p)
    for key,ps in buckets.items():
        if len(ps)<2: continue
        for i in range(min(len(ps),6)):
            for j in range(i+1,min(len(ps),6)):
                p1,p2=ps[i],ps[j]
                # find suffix where predictions from p1/p2 diverge in observable outputs
                states=[]
                for m in models:
                    r1=final(m,p1); r2=final(m,p2)
                    states.append((r1[1],r2[1]))
                # enumerate suffix up to max_suffix
                for SL in range(1,max_suffix+1):
                    for suf in itertools.product(labels,repeat=SL):
                        if time.perf_counter()-t0>time_limit: return None
                        def trace_from(st,s):
                            st=tuple(st); out=[]
                            for lab in s:
                                o=models[0].step(tuple(st),lab) if False else None
                                st=tuple(st); # noop
                            return None
                        # use model-specific stepping
                        trs=[]
                        ok=True
                        for mi,m in enumerate(models):
                            a=states[mi][0]; b=states[mi][1]; ta=[]; tb=[]
                            for lab in suf:
                                try:
                                    oa=m.step(tuple(a),lab); ob=m.step(tuple(b),lab)
                                except Exception: ok=False; break
                                if oa.accepted: a=tuple(oa.state)
                                if ob.accepted: b=tuple(ob.state)
                                ta.append((bool(oa.accepted),tuple(oa.state[:n_obs])))
                                tb.append((bool(ob.accepted),tuple(ob.state[:n_obs])))
                            if not ok: break
                            trs.append((tuple(ta),tuple(tb)))
                        if ok and len(set(trs))>1:
                            return (p1,p2,suf,trs)
    return None
