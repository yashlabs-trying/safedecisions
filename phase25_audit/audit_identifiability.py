"""Controlled identifiability audit: same-observation history collisions and distinguishing suffixes."""
from __future__ import annotations
import json, itertools
from collections import deque
from pathlib import Path
from phase24 import sealed_worlds24 as Q
from phase25 import sealed_worlds25 as S
OUT=Path('reports/phase25-fundamental-audit/raw'); OUT.mkdir(parents=True,exist_ok=True)
ENVS=[('p24_hidden_counter_bonus_v0_dev',Q),('p24_hidden_delayed_pulse_v0_dev',Q),('p24_hidden_counter_gate_v0_dev',Q),
      ('p24_hidden_mod_v0_dev',Q),('p24_hidden_flag_counter_v0_dev',Q),('p24_hidden_two_indep_v0_dev',Q),
      ('p24_hidden_coupled_counters_v0_dev',Q),('p24_hidden_permissions_v0_dev',Q),('p24_hidden_fsm_v0_dev',Q),
      ('p24_hidden_queue_retry_v0_dev',Q),('p24_hidden_state_alias_v0_dev',Q),('p24_hidden_misleading_offset_v0_dev',Q),
      ('p24_hidden_rare_threshold_v0_dev',Q),('p24_hidden_counter_gate_v3_holdout',Q)]
def find_collision(world, max_depth=7):
    labels=list(world.labels()); init=tuple(world.initial())
    # BFS histories up to max_depth, track visible obs -> (full state, history)
    q=deque([(init,(),tuple(world.observe_state(init)))])
    seen_full=set(); seen_vis={}
    best=None
    while q:
        st,hist,obs=q.popleft()
        if st in seen_full: continue
        seen_full.add(st)
        if obs in seen_vis and seen_vis[obs][0]!=st:
            # found collision; prefer shortest combined history
            prev_st,prev_hist=seen_vis[obs]
            cand=(len(hist)+len(prev_hist),prev_hist,hist,prev_st,st,obs)
            if best is None or cand<best: best=cand
        else:
            seen_vis[obs]=(st,hist)
        if len(hist)>=max_depth: continue
        for lab in labels:
            ns,ok=world.try_step(st,lab)
            nst=tuple(ns) if ok else st
            q.append((nst,hist+(lab,),tuple(world.observe_state(nst))))
    return best

def distinguishing_suffix(world, st1, st2, max_len=6):
    labels=list(world.labels())
    # BFS over pairs of full states for a suffix whose observed one-step outcomes differ
    q=deque([(st1,st2,(),False)])
    seen=set()
    while q:
        a,b,seq,div=q.popleft()
        if len(seq)>max_len: continue
        for lab in labels:
            na,oka=world.try_step(a,lab); nb,okb=world.try_step(b,lab)
            na=tuple(na) if oka else a; nb=tuple(nb) if okb else b
            if (oka!=okb) or (tuple(world.observe_state(na))!=tuple(world.observe_state(nb))):
                return list(seq+(lab,)), True
            key=(na,nb)
            if key not in seen and len(seq)+1<max_len:
                seen.add(key); q.append((na,nb,seq+(lab,),False))
    return None, False

def main():
    rows=[]
    for eid,mod in ENVS:
        w=mod.make_world(eid); spec=mod.get_spec(eid)
        labels=list(w.labels())
        col=find_collision(w,max_depth=6)
        rec={"id":eid,"kind":spec['kind'],"n_actions":len(labels),"n_observed":spec['observe_n'],"n_full":len(spec['initial']),"hidden_dim":len(spec['initial'])-spec['observe_n'],
             "same_observation_collision_found":col is not None}
        if col:
            _,h1,h2,s1,s2,obs=col
            seq,found=distinguishing_suffix(w,s1,s2,max_len=5)
            rec.update({"collision_histories":[list(h1),list(h2)],"collision_history_lengths":[len(h1),len(h2)],
                        "distinguishing_suffix_found":found,"shortest_distinguishing_suffix_len":len(seq) if seq else None,
                        "distinguishing_example":seq,"observations_required_bound":len(h1)+len(h2)+(len(seq) if seq else 0)})
        else:
            rec.update({"distinguishing_suffix_found":False,"shortest_distinguishing_suffix_len":None,"note":"no same-observation collision found within history depth 6 and explored state space"})
        rows.append(rec); print(eid,rec['same_observation_collision_found'],rec.get('shortest_distinguishing_suffix_len'),rec.get('observations_required_bound'),flush=True)
    out={"schema":"phase25_audit_identifiability_v1","method":"BFS over action histories up to depth6 finding full-state collisions with identical visible observation; then BFS suffix up to length5 for first observable/acceptance divergence. Bound is a constructive upper bound, not proof of minimality beyond bound; no collision found is bounded negative evidence only.",
         "rows":rows}
    (OUT/'identifiability_audit.json').write_text(json.dumps(out,indent=1,default=str))
    print('wrote identifiability',len(rows))
if __name__=='__main__': main()
