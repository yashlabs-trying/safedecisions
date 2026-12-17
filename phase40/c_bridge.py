"""Interface translation of frozen Phase39 Arm C rule language to real/multi-cell grids.
Learned-rule fields (selector, deltas, push, click map, trigger/target/delay/timer) and
UNKNOWN-on-ambiguity policy are preserved. Translation adds connected-component objects,
click scope (cell/global), and simultaneous rigid motion for multi-cell objects.
No hidden world state or answer data is read."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from collections import Counter, deque
from phase37.grid import GridObservation, GridAction, EMPTY, MASKED, UNKNOWN
DIRS={'left':(0,-1),'right':(0,1),'up':(-1,0),'down':(1,0)}
BACKGROUND=EMPTY
SPECIAL={'wall','switch'}

@dataclass
class CRule:
    controlled:Tuple[str,Any]
    deltas:Dict[str,Tuple[int,int]]
    push:Optional[Tuple[str,Any]]=None
    click_enabled:bool=False
    click_map:Dict[str,str]=field(default_factory=dict)
    click_scope:str='global'
    trigger:str='none'
    target:Optional[Tuple[int,int]]=None
    target_open_color:Optional[str]=None
    switch_pos:Optional[Tuple[int,int]]=None
    switch_obj:Optional[Tuple[str,Any]]=None
    delay:int=0
    timer_tick:int=0
    arm_note:str='C_coins'
    def describe(self):
        return f'A[C_coins/bridge] ctrl={self.controlled} deltas={self.deltas} push={self.push} click={self.click_enabled}/{self.click_scope}/{self.click_map} trig={self.trigger} target={self.target} open={self.target_open_color} delay={self.delay} timer={self.timer_tick} sw={self.switch_pos}/{self.switch_obj}'
    def hash(self): return self.describe()

def _components(grid:GridObservation):
    H,W=grid.height,grid.width; seen=set(); comps=[]; idx=0
    for r in range(H):
        for c in range(W):
            v=grid.cells[r][c]
            if v in (EMPTY,MASKED,UNKNOWN) or v in SPECIAL or (r,c) in seen: continue
            col=v; q=[(r,c)]; seen.add((r,c)); cells=[]
            while q:
                x,y=q.pop(); cells.append((x,y))
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                    nx,ny=x+dx,y+dy
                    if 0<=nx<H and 0<=ny<W and (nx,ny) not in seen and grid.cells[nx][ny]==col:
                        seen.add((nx,ny)); q.append((nx,ny))
            comps.append({'id':idx,'color':col,'cells':tuple(sorted(cells)),'anchor':min(cells),'origin':min(cells)}); idx+=1
    return comps

def _initial_state(grid:GridObservation):
    H,W=grid.height,grid.width
    objs=_components(grid)
    walls={(r,c) for r in range(H) for c in range(W) if grid.cells[r][c]=='wall'}
    markers={(r,c):'switch' for r in range(H) for c in range(W) if grid.cells[r][c]=='switch'}
    return {'h':H,'w':W,'objs':objs,'walls':walls,'markers':markers,'next_id':len(objs)}

def _cell_owner(state,r,c):
    for o in state['objs']:
        if (r,c) in o['cells']: return o
    return None

def _selected_objs(rule,state):
    kind,val=rule.controlled
    if kind=='color': return [o for o in state['objs'] if o['color']==val]
    if kind=='id':
        # anchor tuple from initial grid, or numeric component id
        if isinstance(val,tuple):
            r,c=val
            # find object containing anchor if still present, else original id by anchor map impossible after move; match anchor if cell occupied
            o=_cell_owner(state,r,c)
            if o is not None: return [o]
            return []
        return [o for o in state['objs'] if o['id']==val]
    if kind=='compcolor':
        col,anchor=val; return [o for o in state['objs'] if o['id']==anchor[0] and o['color']==col]
    return []

def _sel_match(sel,obj,state):
    if sel is None: return False
    kind,val=sel
    if kind=='any': return True
    if kind=='color': return obj['color']==val
    if kind=='id':
        if isinstance(val,tuple):
            return obj.get('origin')==val
        return obj['id']==val
    if kind=='compcolor': return obj['color']==val[0] and obj['id']==val[1][0]
    return False

def _snapshot(state):
    H,W=state['h'],state['w']; rows=[[EMPTY]*W for _ in range(H)]
    for (r,c),m in state['markers'].items():
        if 0<=r<H and 0<=c<W: rows[r][c]=m
    for (r,c) in state['walls']:
        if 0<=r<H and 0<=c<W: rows[r][c]='wall'
    for o in state['objs']:
        for r,c in o['cells']:
            if 0<=r<H and 0<=c<W: rows[r][c]=o['color']
    return GridObservation.from_rows(rows)

def _can_place(state,obj,new_cells):
    H,W=state['h'],state['w']; occupied={}
    for o in state['objs']:
        if o['id']==obj['id']: continue
        for cell in o['cells']: occupied[cell]=o
    for r,c in new_cells:
        if not (0<=r<H and 0<=c<W): return False
        if (r,c) in state['walls']: return False
        if (r,c) in occupied: return False
    return True

def simulate_bridge(rule:CRule,initial:GridObservation,actions:List[GridAction],horizon:Optional[int]=None):
    state=_initial_state(initial); tick=0; pending=[]; out=[initial]
    seq=list(actions)+([GridAction.noop()]*(horizon-len(actions)) if horizon is not None else [])
    if horizon is not None: seq=seq[:horizon]
    for a in seq:
        tick+=1
        if a.kind.startswith('move_'):
            name=a.kind[5:]; dr,dc=rule.deltas.get(name,DIRS.get(name,(0,0)))
            if (dr,dc)!=(0,0):
                ctrl=_selected_objs(rule,state)
                # move selected objects as rigid groups; all-or-nothing per object, simultaneous
                moving=[]; pushes=[]
                for obj in ctrl:
                    newc=tuple((r+dr,c+dc) for r,c in obj['cells'])
                    # target occupied by other object?
                    blocker=None
                    for r,c in newc:
                        if not (0<=r<state['h'] and 0<=c<state['w']) or (r,c) in state['walls']:
                            blocker='wall'; break
                        own=_cell_owner(state,r,c)
                        if own is not None and own['id']!=obj['id'] and own not in ctrl:
                            blocker=own; break
                    if blocker=='wall' or blocker is not None:
                        other=blocker if blocker!='wall' else None
                        if other is not None and rule.push is not None and _sel_match(rule.push,other,state):
                            pushed_cells=tuple((r+dr,c+dc) for r,c in other['cells'])
                            # check push destination free of third-party cells/limits
                            occ_other={cell for o in state['objs'] if o['id'] not in (obj['id'],other['id']) for cell in o['cells']}
                            if all(0<=r<state['h'] and 0<=c<state['w'] and (r,c) not in state['walls'] and (r,c) not in occ_other for r,c in pushed_cells):
                                moving.append((obj,newc)); pushes.append((other,pushed_cells))
                            # if blocked, this object stays
                        # else stays
                    else:
                        moving.append((obj,newc))
                # apply pushes if destination not conflicting with moving ctrl cells
                for obj,newc in moving: obj['cells']=newc
                seenpush=set()
                for other,pc in pushes:
                    if other['id'] in seenpush: continue
                    # ensure push target not occupied by ctrl final cells
                    if any(cell in set(c for o in state['objs'] for c in o['cells']) for cell in pc):
                        # conflict: skip this push (simplified)
                        continue
                    other['cells']=pc; seenpush.add(other['id']); other['anchor']=min(pc)
                # marker trigger: any object cell on a switch marker
                for o in state['objs']:
                    for sp in state['markers']:
                        if sp in o['cells'] and rule.trigger=='switch' and sp==rule.switch_pos and (_sel_match(rule.switch_obj,o,state) if rule.switch_obj else True):
                            pending.append((tick+rule.delay,rule.target,rule.target_open_color))
        elif a.kind=='click' and rule.click_enabled:
            hit=_cell_owner(state,a.row,a.col)
            if rule.click_scope=='cell':
                if hit is not None and hit['color'] in rule.click_map: hit['color']=rule.click_map[hit['color']]
            else:
                for o in state['objs']:
                    if o['color'] in rule.click_map: o['color']=rule.click_map[o['color']]
        if rule.trigger=='timer' and tick==rule.timer_tick and rule.target is not None:
            pending.append((tick,rule.target,rule.target_open_color))
        keep=[]
        for due,target,openc in pending:
            if tick>=due:
                if target is not None:
                    # target anchor coordinate or object id
                    obj=None
                    if isinstance(target,tuple): obj=_cell_owner(state,*target)
                    else: obj=next((o for o in state['objs'] if o['id']==target),None)
                    if obj is not None and openc is not None: obj['color']=openc
            else: keep.append((due,target,openc))
        pending=keep
        out.append(_snapshot(state))
    return out

def _moved_color_delta(prev:GridObservation,after:GridObservation,color):
    old=[(r,c) for r in range(prev.height) for c in range(prev.width) if prev.cells[r][c]==color]
    new=[(r,c) for r in range(after.height) for c in range(after.width) if after.cells[r][c]==color]
    if not old: return set()
    if old==new: return {(0,0)}
    if len(old)!=len(new): return set()
    deltas={(nr-r,nc-c) for r,c in old[:1] for nr,nc in new}
    out=set()
    for d in deltas:
        if {(r+d[0],c+d[1]) for r,c in old if 0<=r+d[0]<after.height and 0<=c+d[1]<after.width}==set(new): out.add(d)
    return out

def _infer_click_options(episodes,initial):
    changed=[]; creation=False
    for ep in episodes:
        prev=ep.initial
        for a,after in zip(ep.actions,ep.observations[1:]):
            if a.kind=='click':
                for r in range(min(prev.height,after.height)):
                    for c in range(min(prev.width,after.width)):
                        b=prev.cells[r][c]; ac=after.cells[r][c]
                        if b!=ac:
                            changed.append((r,c,b,ac,a.row,a.col))
                            if b in (EMPTY,MASKED,'wall','switch'): creation=True
            prev=after
    opts=[(False,{},'global')]
    if not changed or creation: return opts
    # global map if every changed cell pair consistent
    gmap={}
    for r,c,b,ac,ar,acol in changed:
        if b in gmap and gmap[b]!=ac: gmap=None; break
        gmap[b]=ac
    if gmap:
        opts.append((True,dict(gmap),'global'))
    # cell-local map if changes are only at clicked cells or same pair
    cmap={}
    for r,c,b,ac,ar,acol in changed:
        if (r,c)==(ar,acol):
            if b in cmap and cmap[b]!=ac: cmap=None; break
            cmap[b]=ac
    if cmap and any((r,c)==(ar,acol) for r,c,b,ac,ar,acol in changed):
        opts.append((True,dict(cmap),'cell'))
    # dedupe
    uniq=[]; seen=set()
    for x in opts:
        key=(x[0],tuple(sorted(x[1].items())),x[2])
        if key not in seen: seen.add(key); uniq.append(x)
    return uniq

def _infer_triggers(episodes,initial):
    """Infer timer/switch-driven static-object color changes (frozen Arm C style)."""
    init_comps=_components(initial)
    specs=[]; targets=[]
    for o in init_comps:
        anchor=o['anchor']; cells=o['cells']; oldcol=o['color']
        # target static object: all its cells change to same new color at some tick
        changes=[]
        for ep in episodes:
            ch=None
            for t,obs in enumerate(ep.observations[1:],1):
                cols={obs.cells[r][c] for r,c in cells if r<obs.height and c<obs.width}
                if len(cols)==1 and next(iter(cols)) not in (oldcol,EMPTY,MASKED,UNKNOWN,'wall','switch'):
                    newcol=next(iter(cols)); ch=(t,newcol); break
            if ch: changes.append((ep,ch[0],ch[1]))
        if not changes: continue
        newcols={nc for _,_,nc in changes}
        if len(newcols)!=1: continue
        newcol=next(iter(newcols)); targets.append((anchor,newcol))
        ticks=[t for _,t,_ in changes]
        if len(set(ticks))==1 and len(changes)==len(episodes):
            specs.append((anchor,newcol,('timer',int(ticks[0]))))
        # switch trigger: first non-special color appearing at a switch marker
        markers=[(r,c) for r in range(initial.height) for c in range(initial.width) if initial.cells[r][c]=='switch']
        for sp in markers:
            delays=[]; arrive_cols=set(); ok=True
            for ep,tchg,nc in changes:
                prev_occ=ep.initial.cells[sp[0]][sp[1]] if sp[0]<ep.initial.height and sp[1]<ep.initial.width else EMPTY
                arr=None; arrcol=None
                for t,obs in enumerate(ep.observations[1:],1):
                    v=obs.cells[sp[0]][sp[1]] if sp[0]<obs.height and sp[1]<obs.width else EMPTY
                    if v not in (EMPTY,MASKED,'switch','wall') and prev_occ in (EMPTY,'switch'):
                        arr=t; arrcol=v; break
                    prev_occ=v
                if arr is None or arr>tchg: ok=False; break
                delays.append(tchg-arr); arrive_cols.add(arrcol)
            if ok and len(set(delays))==1 and len(arrive_cols)==1:
                specs.append((anchor,newcol,('switch',sp,('color',next(iter(arrive_cols))),int(delays[0]))))
    return targets,specs

def fit_bridge(episodes,arm='C',max_rules=320):
    if not episodes: return [], []
    initial=episodes[0].initial; objs=_components(initial)
    colors=sorted({o['color'] for o in objs})
    # selector hypotheses: colors and connected components (ids via anchors)
    selectors=[('color',c) for c in colors]
    for o in objs:
        if sum(1 for x in objs if x['color']==o['color'])>1:
            selectors.append(('id',o['anchor']))
    # per-selector candidate delta maps
    delta_maps=[]
    default={k:v for k,v in DIRS.items()}
    delta_maps.append(default)
    delta_maps.append({k:(0,0) for k in DIRS})
    # observed deltas per action for each color
    obs_delta={}
    for ep in episodes:
        prev=ep.initial
        for a,after in zip(ep.actions,ep.observations[1:]):
            if a.kind.startswith('move_'):
                name=a.kind[5:]
                for col in colors:
                    ds=_moved_color_delta(prev,after,col)
                    if (0,0) in ds and len(ds)>1: ds=ds-{(0,0)}
                    if len(ds)==1:
                        d=next(iter(ds)); obs_delta.setdefault((col,name),set()).add(d)
            prev=after
    for col in colors:
        dm={}
        ok=True
        for k in DIRS:
            ds=obs_delta.get((col,k),set())
            if len(ds)==1: dm[k]=next(iter(ds))
            else: dm[k]=DIRS[k]
        if dm!=default: delta_maps.append(dm)
    # click options
    click_opts=_infer_click_options(episodes,initial)
    # push candidates: none + colors
    push_opts=[None]+[('color',c) for c in colors]
    # trigger specs
    targets,specs=_infer_triggers(episodes,initial)
    trigger_opts=[None]+[(a,open_col,spec) for a,open_col,spec in specs]
    rules=[]
    for ctrl in selectors:
        for dm in delta_maps:
            for ce,cm,scope in click_opts:
                for push in push_opts:
                    triglist=trigger_opts if trigger_opts else [None]
                    for tr in triglist:
                        r=CRule(controlled=ctrl,deltas=dict(dm),push=push,click_enabled=ce,click_map=dict(cm),click_scope=scope,arm_note=arm)
                        if tr is not None:
                            anchor,open_col,spec=tr; r.target=anchor; r.target_open_color=open_col
                            if spec[0]=='timer': r.trigger='timer'; r.timer_tick=spec[1]
                            else: r.trigger='switch'; r.switch_pos=spec[1]; r.switch_obj=spec[2]; r.delay=spec[3]
                        rules.append(r)
                        if len(rules)>=max_rules: break
                    if len(rules)>=max_rules: break
                if len(rules)>=max_rules: break
            if len(rules)>=max_rules: break
        if len(rules)>=max_rules: break
    # filter
    survivors=[]; elim=[]
    for r in rules:
        bad=None
        for ei,ep in enumerate(episodes):
            try: sim=simulate_bridge(r,ep.initial,ep.actions,horizon=len(ep.actions))
            except Exception as exc:
                bad={'episode':ei,'step':0,'error':str(exc)}; break
            if len(sim)!=len(ep.observations) or any(sim[i].cells!=ep.observations[i].cells for i in range(len(ep.observations))):
                for i,obs in enumerate(ep.observations):
                    if i>=len(sim) or sim[i].cells!=obs.cells:
                        bad={'episode':ei,'step':i,'pred_hash':sim[i].hash() if i<len(sim) else None,'obs_hash':obs.hash()}; break
                break
        if bad is None: survivors.append(r)
        else: elim.append({'rule':r.describe(),'witness':bad})
    seen=set(); uniq=[]
    for r in survivors:
        k=r.describe()
        if k not in seen: seen.add(k); uniq.append(r)
    return uniq,elim

def choose_probe_bridge(episodes,survivors,initial,budget_left,arm='C'):
    """Frozen Arm C-style probe scoring translated to legal public grid sequences (reset included)."""
    if not survivors or budget_left<=1: return None
    objs=_components(initial); occupied=[o['anchor'] for o in objs]
    empty=None
    for r in range(initial.height):
        for c in range(initial.width):
            if initial.cells[r][c]==EMPTY: empty=(r,c); break
        if empty: break
    cands=[]
    if occupied: cands.append(('click_occupied',[GridAction.click(*occupied[0])]+[GridAction.noop()]*5))
    if empty: cands.append(('click_empty',[GridAction.click(*empty)]+[GridAction.noop()]*5))
    cands.append(('no_contact_wait',[GridAction.noop()]*7))
    cands.append(('move_cycle',[GridAction.move('left'),GridAction.move('right'),GridAction.move('up'),GridAction.move('down')]+[GridAction.noop()]*3))
    cands.append(('delayed_move',[GridAction.noop(),GridAction.noop(),GridAction.move('right'),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop()]))
    best=None
    for name,seq in cands:
        cost=1+len(seq)
        if cost>budget_left: continue
        sigs={}
        for r in survivors:
            traj=simulate_bridge(r,initial,seq,horizon=len(seq)); sig=tuple(g.hash() for g in traj[1:]); sigs[sig]=sigs.get(sig,0)+1
        distinct=len(sigs)
        timing_bonus=1 if name in ('no_contact_wait','delayed_move') else 0
        key=(distinct,timing_bonus,-cost) if arm in ('C_coins','C','Hybrid') else (distinct,-cost,0)
        if best is None or key>best[0]: best=(key,name,seq,distinct,cost)
    if best is None or best[3]<=1: return None
    return {'name':best[1],'sequence':best[2],'distinct':best[3],'cost':best[4],'actions':[GridAction.protocol('reset','reset')]+best[2]}
