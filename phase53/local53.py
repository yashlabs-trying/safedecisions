"""Phase53 local rule value filter and short-sequence scoring."""
from __future__ import annotations
from phase37.grid import GridObservation,GridAction,EMPTY
from phase40.c_bridge import simulate_bridge
from phase51.local import local_fit
from phase46.hidden import step_state
from phase45.planner import mismatch

def local_rules_value(episodes):
    rules,score=local_fit(episodes); kept=[]
    for r in rules:
        effect=False; matches=0; total=0
        for ep in episodes:
            prev=ep.initial
            for a,after in zip(ep.actions,ep.observations[1:]):
                total+=1
                try:
                    p=simulate_bridge(r,prev,[a],horizon=1)[-1]
                    if p.cells!=prev.cells: effect=True
                    if p.cells==after.cells: matches+=1
                except Exception: pass
                prev=after
        if effect: kept.append((r,{'matches':matches,'total':total,'nonvacuous':True}))
    return [r for r,_ in kept],{r.describe():s for r,s in kept}

def sequence_plan(cur,hidden,goal,mask,names,rules,depth=3,node_limit=400):
    if not rules: return None
    moves=[GridAction.move(x) for x in ('left','right','up','down') if x in names]
    if 'noop' in names: moves.append(GridAction.noop())
    start=(cur,tuple(hidden) if hidden else ()); best=None; nodes=0; init_mis=mismatch(cur,goal,mask)
    def rec(st,path):
        nonlocal best,nodes
        if nodes>=node_limit or len(path)>=depth: return
        for a in moves:
            nodes+=1
            for r in rules:
                try: ns=step_state(r,st,a)
                except Exception: continue
                nm=mismatch(ns[0],goal,mask)
                if nm<init_mis and (best is None or nm<best[0]): best=(nm,a,path+[a],r.describe())
                if nm<mismatch(st[0],goal,mask): rec(ns,path+[a])
    rec(start,[])
    if best: return {'first':best[1],'pred_mismatch':best[0],'seq':[a.text for a in best[2]],'rule':best[3],'nodes':nodes}
    return None
