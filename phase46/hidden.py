"""Hidden overlap state: controlled color hidden under target; next action reveals/moves it and consumes cover."""
from __future__ import annotations
from collections import deque
from phase37.grid import GridObservation,GridAction,EMPTY,MASKED
from phase40.c_bridge import DIRS
from phase45.contact import predict_step
from phase45.planner import mismatch,legal_actions,centroid_action

def make_state(grid,hidden=None): return (grid,tuple(hidden) if hidden else ())
def hide_info(rule,grid,action):
    if not getattr(rule,'contact_overlap',False) or rule.controlled[0]!='color' or not action.kind.startswith('move_'): return None
    ctrl=rule.controlled[1]; target=getattr(rule,'contact_target_color',None)
    if not target: return None
    dr,dc=DIRS[action.kind[5:]]
    for r in range(grid.height):
        for c in range(grid.width):
            if grid.cells[r][c]!=ctrl: continue
            nr,nc=r+dr,c+dc
            if 0<=nr<grid.height and 0<=nc<grid.width and grid.cells[nr][nc]==target:
                return (ctrl,(nr,nc),(nr,nc))
    return None

def step_state(rule,state,action):
    grid,hidden=state
    if hidden:
        ctrl,cell,cover=hidden[0]
        if action.kind.startswith('move_'):
            dr,dc=DIRS[action.kind[5:]]; nr,nc=cell[0]+dr,cell[1]+dc
        elif action.kind=='noop': nr,nc=cell
        else: return state
        rows=[list(r) for r in grid.cells]
        rows[cover[0]][cover[1]]=EMPTY  # cover is consumed when hidden mover resolves
        if 0<=nr<grid.height and 0<=nc<grid.width and rows[nr][nc]==EMPTY:
            rows[nr][nc]=ctrl
        elif 0<=cell[0]<grid.height and 0<=cell[1]<grid.width:
            rows[cell[0]][cell[1]]=ctrl
        return (GridObservation.from_rows(rows),())
    # normal / contact hide
    base=predict_step(rule,grid,action)
    hi=hide_info(rule,grid,action)
    if hi and action.kind.startswith('move_'):
        # predict_step already removes visible mover for blocked contact; verify it was blocked
        from phase40.c_bridge import simulate_bridge
        block=simulate_bridge(rule,grid,[action],horizon=1)[-1]
        if block.cells==grid.cells and base.cells!=grid.cells:
            return (base,(hi,))
    return (base,())

def infer_hidden(prev,action,after,cur_hidden,rules):
    if cur_hidden:
        # resolution action occurred; accept resolving step if any rule matches and drop hidden
        return ()
    for r in rules:
        hi=hide_info(r,prev,action)
        if hi:
            # visible mover removed, target unchanged, no other changes
            rows=[list(x) for x in prev.cells]
            for rr in range(prev.height):
                for cc in range(prev.width):
                    if prev.cells[rr][cc]==hi[0]: rows[rr][cc]=EMPTY
            if GridObservation.from_rows(rows).cells==after.cells:
                return (hi,)
    return ()

def plausible_hidden(prev,after,rules):
    out=[]
    for r in rules:
        if getattr(r,'contact_overlap',False) and r.controlled[0]=='color':
            col=r.controlled[1]; target=getattr(r,'contact_target_color',None)
            old=[(rr,cc) for rr in range(prev.height) for cc in range(prev.width) if prev.cells[rr][cc]==col]
            if old and not any(after.cells[rr][cc]==col for rr in range(after.height) for cc in range(after.width)):
                for rr,cc in old:
                    for dr,dc in DIRS.values():
                        nr,nc=rr+dr,cc+dc
                        if 0<=nr<prev.height and 0<=nc<prev.width and prev.cells[nr][nc]==target and after.cells[nr][nc]==target:
                            if (col,(nr,nc),(nr,nc)) not in out: out.append((col,(nr,nc),(nr,nc)))
    return out

def choose_action(arm,cur,hidden,goal,mask,names,rules,max_actions_left,prev=None):
    # arm: B tracking+greedy, C lookahead no tracking, D tracking+lookahead
    track=arm in ('B','D'); look=arm in ('C','D')
    mis=mismatch(cur,goal,mask)
    acts=legal_actions(cur,goal,mask,names,all_occupied_clicks=False)
    info={'initial_mismatch':mis,'method':'none','nodes':0,'dups':0,'limit':None,'hidden_before':hidden,'actions_legal':len(acts)}
    def step_any(state,a):
        outs=[]
        for r in rules:
            try: outs.append(step_state(r,state,a) if track else (predict_step(r,state[0],a),()))
            except Exception: pass
        return outs
    if look and acts and mis>0:
        # preserve hidden-state branches even when visible grids match
        init=(cur,tuple(hidden) if track and hidden else ())
        q=deque([(init,[])]); seen={(init[0].hash(),init[1])}; nodes=dups=0; found=None; lim=None
        while q and nodes<1500:
            st,path=q.popleft(); nodes+=1
            if mismatch(st[0],goal,mask)==0 and path: found=path; break
            if len(path)>=5: continue
            for a in acts:
                for ns in step_any(st,a):
                    key=(ns[0].hash(),ns[1] if track else ())
                    if key in seen: dups+=1; continue
                    seen.add(key); q.append((ns,path+[a]))
        if nodes>=1500: lim='node_limit'
        info.update(nodes=nodes,dups=dups,limit=lim,method='hidden_bfs' if track else 'bfs')
        if found:
            info['path']=[a.text for a in found]; return found[0],info
    # greedy (both B and D fallback; B primary) or C fallback
    if acts and mis>0:
        best=None
        for a in acts:
            pms=[]
            if track:
                for ns in step_any((cur,tuple(hidden) if hidden else ()),a): pms.append(mismatch(ns[0],goal,mask))
            else:
                for ns in step_any((cur,()),a): pms.append(mismatch(ns[0],goal,mask))
            if not pms: continue
            nm=min(pms)
            if best is None or nm<best[0]: best=(nm,a)
        if best and best[0]<mis:
            info.update(method='hidden_greedy' if track else 'greedy',best_mismatch=best[0]); return best[1],info
    a=centroid_action(cur,goal,names)
    if a is not None:
        info['method']='heuristic_centroid'; return a,info
    return None,info
