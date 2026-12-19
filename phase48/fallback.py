"""Fallback search through flat mismatch plateau for Phase46 greedy."""
from __future__ import annotations
from collections import deque
import time
from phase45.planner import mismatch,legal_actions
from phase46.hidden import step_state
from phase37.grid import EMPTY,GridObservation,GridAction

def fallback_plan(cur,hidden,goal,mask,names,rules,max_nodes=160000,max_seconds=45.0):
    start=(cur,tuple(hidden) if hidden else ())
    q=deque([(start,[])]); seen={(cur.hash(),start[1])}; nodes=0; dups=0; t0=time.time(); found=None; stop=None
    acts=[a for a in legal_actions(cur,goal,mask,names,False) if a.kind in ('move_left','move_right','move_up','move_down','noop')]
    while q:
        if nodes>=max_nodes: stop='node_limit'; break
        if time.time()-t0>max_seconds: stop='time_limit'; break
        st,path=q.popleft(); nodes+=1
        if mismatch(st[0],goal,mask)==0 and path: found=path; break
        for a in acts:
            outs=[]
            for r in rules:
                try: outs.append(step_state(r,st,a))
                except Exception: pass
            for ns in outs:
                key=(ns[0].hash(),ns[1])
                if key in seen: dups+=1; continue
                seen.add(key); q.append((ns,path+[a]))
    info={'method':'fallback_bfs','nodes':nodes,'dups':dups,'limit':stop,'fallback':True,'path':[a.text for a in found] if found else None}
    return (found[0] if found else None),info

def fallback_fast_contact(cur,hidden,goal,mask,rules,names,max_nodes=250000,max_seconds=45.0):
    """Fast BFS for single controlled visible cell + static target colors with one-step hidden overlap."""
    import time as _t
    cont=[r for r in rules if getattr(r,'contact_overlap',False) and r.controlled[0]=='color']
    if not cont: return None,{'fast_early':'no_cont'}
    # choose contact targets union; restrict to rules same controlled color and contact target colors
    ctrl=cont[0].controlled[1]; targets=set(getattr(r,'contact_target_color',None) for r in cont); targets.discard(None)
    if len(targets)!=1: return None,{'fast_early':'targets','targets':list(targets)}
    tcol=next(iter(targets))
    H,W=cur.height,cur.width
    ctrl_cells=frozenset((r,c) for r in range(H) for c in range(W) if cur.cells[r][c]==ctrl)
    if not hidden and len(ctrl_cells)!=1: return None,{'fast_early':'ctrl_cells','n':len(ctrl_cells),'hidden':hidden}
    target_cells=frozenset((r,c) for r in range(H) for c in range(W) if cur.cells[r][c]==tcol)
    static={(r,c):cur.cells[r][c] for r in range(H) for c in range(W) if cur.cells[r][c] not in (EMPTY,ctrl,tcol)}
    goal_map={(r,c):goal.cells[r][c] for r in range(min(H,goal.height)) for c in range(min(W,goal.width))}
    mask_pairs=[(r,c) for r in range(min(H,len(mask))) for c in range(min(W,len(mask[r]))) if mask[r][c]]
    def cellval(r,c,ctrlp,targets,hidden):
        if hidden and hidden[1]==(r,c): return tcol
        if (r,c) in targets: return tcol
        if ctrlp is not None and ctrlp==(r,c): return ctrl
        return static.get((r,c),EMPTY)
    def mism(ctrlp,targets,hidden):
        return sum(1 for r,c in mask_pairs if cellval(r,c,ctrlp,targets,hidden)!=goal_map.get((r,c),EMPTY))
    hid0=hidden[0] if hidden else None
    start=(next(iter(ctrl_cells)) if not hid0 else None,target_cells,hid0)
    q=deque([(start,[])]); seen={start}; nodes=dups=0; found=None; stop=None; t0=_t.time()
    deltas={'left':(0,-1),'right':(0,1),'up':(-1,0),'down':(0,0),'noop':(0,0)}
    deltas['down']=(1,0)
    while q:
        if nodes>=max_nodes: stop='node_limit'; break
        if _t.time()-t0>max_seconds: stop='time_limit'; break
        (pos,tg,hid),path=q.popleft(); nodes+=1
        if mism(None if hid else pos,tg,hid)==0 and path:
            found=path; break
        for name in ('left','right','up','down','noop'):
            if name+'' not in names and name not in names: continue
            dr,dc=deltas[name]
            if hid is not None:
                hctrl,hcell,hcover=hid
                # consume cover at hidden cell; move/noop reveals
                ntg=frozenset(x for x in tg if x!=hcell)
                if name=='noop': npos=hcell
                else:
                    np=(hcell[0]+dr,hcell[1]+dc)
                    if 0<=np[0]<H and 0<=np[1]<W and (np[0],np[1]) not in static and (np[0],np[1]) not in ntg and np!=(hcell if False else (-1,-1)):
                        npos=np
                    else: npos=hcell
                # if entering another target cell, hide there
                if npos in ntg:
                    ns=(None,ntg,(ctrl,npos,tcol))
                else:
                    ns=(npos,ntg,None)
                ns=(ns[0],ns[1],ns[2])
            else:
                if name=='noop':
                    ns=(pos,tg,None)
                else:
                    np=(pos[0]+dr,pos[1]+dc)
                    if not(0<=np[0]<H and 0<=np[1]<W) or np in static:
                        ns=(pos,tg,None)
                    elif np in tg:
                        # contact hide: visible ctrl disappears under target
                        ns=(None,tg,(ctrl,np,tcol))
                    else:
                        ns=(np,tg,None)
            if ns in seen: dups+=1; continue
            seen.add(ns); q.append((ns,path+[name]))
    info={'method':'fallback_fast_bfs','nodes':nodes,'dups':dups,'limit':stop,'fallback':True,'path':found}
    first=None
    if found:
        x=found[0]; first=GridAction.noop() if x=='noop' else GridAction.move(x)
    return first,info
