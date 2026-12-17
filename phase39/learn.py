"""Common grid/object evidence path and three architecture-specific learners (A local synthesis, B relational, C causal)."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List,Dict,Tuple,Any,Optional
import copy,hashlib,json,random
from phase37.grid import GridObservation,GridAction,EMPTY,MASKED,UNKNOWN
from phase39.toy import World,Obj,DIRS,public_objects
DIRVEC=DIRS
@dataclass
class Rule:
    controlled:Tuple[str,Any]  # ('id',idx) or ('color',color)
    deltas:Dict[str,Tuple[int,int]]
    push:Optional[Tuple[str,Any]]=None
    click_map:Dict[str,str]=field(default_factory=dict)
    click_enabled:bool=False
    trigger:str='none'  # none/switch/timer
    target:Optional[int]=None
    target_open_color:Optional[str]=None
    switch_pos:Optional[Tuple[int,int]]=None
    switch_obj:Optional[Tuple[str,Any]]=None
    delay:int=0; timer_tick:int=0
    arm_note:str=''
    def describe(self):
        return f'A[{self.arm_note}] ctrl={self.controlled} deltas={self.deltas} push={self.push} click={self.click_enabled}/{self.click_map} trig={self.trigger} target={self.target} delay={self.delay} timer={self.timer_tick} sw={self.switch_pos}/{self.switch_obj}'
    def causal_parents(self):
        if self.trigger=='timer': return ('timer',self.timer_tick)
        if self.trigger=='switch': return ('switch',self.switch_pos,self.switch_obj,self.delay)
        if self.click_enabled: return ('click',tuple(self.click_map.items()))
        return ('none',)
def objects_from_grid(grid:GridObservation):
    objs={}; walls=set(); markers={}; idx=0
    for r in range(grid.height):
        for c in range(grid.width):
            v=grid.cells[r][c]
            if v in (EMPTY,MASKED,UNKNOWN): continue
            if v=='wall': walls.add((r,c))
            elif v=='switch': markers[(r,c)]='switch'
            else: objs[idx]={'id':idx,'color':v,'r':r,'c':c}; idx+=1
    return objs,walls,markers
def _select(rule,objs):
    kind,val=rule.controlled
    if kind=='id': return [objs[val]] if val in objs else []
    return [o for o in objs.values() if o['color']==val]
def _push_select(rule,objs,ctrl,blocked_id=None):
    if rule.push is None: return None
    kind,val=rule.push
    for o in objs.values():
        if o['id'] in [x['id'] for x in ctrl] or o['id']==blocked_id: continue
        if kind=='id' and o['id']==val: return o
        if kind=='color' and o['color']==val: return o
        if kind=='any': return o
    return None
def simulate(rule:Rule,initial:GridObservation,actions:List[GridAction],horizon:Optional[int]=None):
    objs,walls,markers=objects_from_grid(initial); tick=0; pending=[]; out=[initial]
    seq=list(actions)+([GridAction.noop()]*(horizon-len(actions)) if horizon else [])
    for a in seq[:horizon] if horizon else seq:
        tick+=1; ctrl=_select(rule,objs)
        if a.kind.startswith('move_') and ctrl:
            dr,dc=rule.deltas.get(a.kind[5:],(0,0))
            for c in ctrl:
                nr,nc=c['r']+dr,c['c']+dc
                if not (0<=nr<initial.height and 0<=nc<initial.width) or (nr,nc) in walls: continue
                occ={ (o['r'],o['c']):o for o in objs.values() if o['id']!=c['id'] }
                if (nr,nc) in occ:
                    other=occ[(nr,nc)]
                    pushable=_push_select(rule,objs,ctrl,blocked_id=c['id'])
                    if pushable and pushable['id']==other['id']:
                        br,bc=nr+dr,nc+dc
                        if 0<=br<initial.height and 0<=bc<initial.width and (br,bc) not in walls and (br,bc) not in {(o['r'],o['c']) for o in objs.values() if o['id'] not in (c['id'],other['id'])}:
                            other['r'],other['c']=br,bc; c['r'],c['c']=nr,nc
                            if rule.trigger=='switch' and rule.switch_pos==(br,bc) and _sel_match(rule.switch_obj,other): pending.append((tick+rule.delay,rule.target))
                    # else blocked
                else:
                    c['r'],c['c']=nr,nc
        elif a.kind=='click' and rule.click_enabled:
            hit=next((o for o in objs.values() if (o['r'],o['c'])==(a.row,a.col)),None)
            if hit:
                mp=rule.click_map
                if hit['color'] in mp: hit['color']=mp[hit['color']]
                else:
                    # generic toggle fallback only if mapping evidence absent
                    pass
        if rule.trigger=='timer' and tick==rule.timer_tick and rule.target is not None:
            pending.append((tick,rule.target))
        keep=[]
        for due,target in pending:
            if tick>=due and target in objs:
                if rule.target_open_color: objs[target]['color']=rule.target_open_color
            elif tick<due: keep.append((due,target))
        pending=keep
        rows=[[EMPTY for _ in range(initial.width)] for _ in range(initial.height)]
        for (r,c),m in markers.items():
            if 0<=r<initial.height and 0<=c<initial.width: rows[r][c]=m
        for (r,c) in walls:
            if 0<=r<initial.height and 0<=c<initial.width: rows[r][c]='wall'
        for o in objs.values(): rows[o['r']][o['c']]=o['color']
        out.append(GridObservation.from_rows(rows))
    return out
def _sel_match(sel,obj):
    if sel is None: return False
    kind,val=sel
    if kind=='id': return obj['id']==val
    if kind=='color': return obj['color']==val
    if kind=='any': return True
    return False
@dataclass
class Episode:
    initial:GridObservation; actions:List[GridAction]; observations:List[GridObservation]
@dataclass
class LearnerResult:
    arm:str; survivors:List[Rule]; eliminations:List[Dict[str,Any]]; evidence:List[Episode]; probes:List[Dict[str,Any]]=field(default_factory=list); actions_used:int=0; fit_calls:int=0; truncated:bool=False
    def predict_trajectory(self,initial,actions,horizon=80):
        if not self.survivors: return [],'UNKNOWN',[]
        preds=[simulate(r,initial,actions,horizon) for r in self.survivors]
        # longest prefix where all candidates exist and agree at every step (exact grid)
        out=[]; reasons=[]
        for t in range(1,horizon+1):
            vals={p[t].cells for p in preds if t<len(p)}
            if len(vals)!=1: reasons.append(f'disagreement_step_{t}'); break
            out.append(preds[0][t])
        return out,'UNIQUE' if len(out)==horizon else 'UNKNOWN',reasons
def _infer_trigger_candidates(episodes,objs,initial0,markers,target_id,open_color,records):
    cands=[]; changes=[]
    for ei,ep in enumerate(episodes):
        prev=ep.initial
        for t,(a,obs) in enumerate(zip(ep.actions,ep.observations[1:]),1):
            # check target color change at tick t; target object position fixed (door static); locate by initial target id pos unless moved (door)
            # find initial target current color via sim? simpler track color at target's initial position from initial grid
            pass
    # Use observed color change at target initial cell across episode; infer ticks and trigger events using simulation-free observation positions
    tgt_pos=None; _,_,_=objects_from_grid(initial0)
    # determine target initial cell from target_id via objects_from_grid(initial0) ordering
    objs0,_,_=objects_from_grid(initial0); tgt=objs0.get(target_id); tgt_pos=(tgt['r'],tgt['c']) if tgt else None
    if not tgt_pos: return []
    change_ticks=[]
    for ep in episodes:
        prevcol=ep.initial.cell(*tgt_pos); seen=False
        for t,obs in enumerate(ep.observations[1:],1):
            if obs.height>tgt_pos[0] and obs.width>tgt_pos[1]:
                col=obs.cell(*tgt_pos)
                if col==open_color and prevcol!=open_color and not seen:
                    change_ticks.append((ep,t)); seen=True
                prevcol=col
    if not change_ticks: return []
    # Timer candidate: change tick(s) equal per episode independent of action
    ticks=[t for ep,t in change_ticks]
    if len(set(ticks))==1:
        # arms differ in prior/selection? keep candidate; prefix order marker
        cands.append(('timer',int(ticks[0])))
    # Switch candidate: crate/movable enters marker cell at tick arrive; delay=change_tick-arrive
    delays=set(); sw_positions=list(markers.keys())
    for ep,tchg in change_ticks:
        # find object (non-target) at switch marker at/after arrival; infer from changed cells: cell marker was empty/marker before, occupied by non-target after
        for spr in sw_positions:
            last_arr=None; prev_occ=ep.initial.cell(*spr) if (0<=spr[0]<ep.initial.height and 0<=spr[1]<ep.initial.width) else EMPTY
            for t,obs in enumerate(ep.observations[1:],1):
                if spr[0]<obs.height and spr[1]<obs.width:
                    occ=obs.cell(*spr)
                    if occ not in (EMPTY,MASKED,'switch','wall') and prev_occ in (EMPTY,'switch'):
                        last_arr=(t,occ)
                    prev_occ=occ
            if last_arr and tchg>=last_arr[0]:
                delays.add((spr,last_arr[1],tchg-last_arr[0]))
    if len(delays)==1:
        spr,col,delay=next(iter(delays)); cands.append(('switch',spr,('color',col),int(delay)))
    return cands
def fit_rules(episodes:List[Episode],arm:str='A'):
    """Generate executable candidate rules from public episodes, simulate/filter all observations."""
    if not episodes: return [], []
    initial0=episodes[0].initial; objs0,walls,markers=objects_from_grid(initial0)
    # infer controlled selector + per-action deltas from moved objects
    action_deltas={}; moved_ids=set(); clicked_maps={}
    for ep in episodes:
        prev_objs,_,_=objects_from_grid(ep.initial); prev=ep.initial
        for t,(a,obs) in enumerate(zip(ep.actions,ep.observations[1:]),1):
            cur_objs,walls,markers=objects_from_grid(obs)
            if a.kind.startswith('move_'):
                # match objects by color nearest; infer deltas from any object that moved to a previously empty cell
                prev_cells={(o['color'],o['r'],o['c']) for o in prev_objs.values()}; cur_cells={(o['color'],o['r'],o['c']) for o in cur_objs.values()}
                for o in prev_objs.values():
                    # same color object moved: find cur object same color not same position, near
                    matches=[x for x in cur_objs.values() if x['color']==o['color'] and (x['r'],x['c'])!=(o['r'],o['c'])]
                    if len(matches)==1:
                        dr=matches[0]['r']-o['r']; dc=matches[0]['c']-o['c']
                        if abs(dr)+abs(dc)==1: action_deltas.setdefault(a.kind[5:],set()).add((dr,dc)); moved_ids.add((o['r'],o['c']))
            elif a.kind=='click' and a.row is not None and a.col is not None:
                if 0<=a.row<prev.height and 0<=a.col<prev.width and 0<=a.row<obs.height and 0<=a.col<obs.width:
                    bc=prev.cell(a.row,a.col); ac=obs.cell(a.row,a.col)
                    if bc!=ac and bc not in (EMPTY,MASKED,'wall','switch') and ac not in (EMPTY,MASKED,'wall','switch'):
                        clicked_maps.setdefault(bc,set()).add(ac)
            prev=obs; prev_objs=cur_objs
    # deltas dict choose single; if multiple candidate values later maybe expand
    deltas={k:next(iter(v)) for k,v in action_deltas.items()}
    for k in ('left','right','up','down'):
        if k not in deltas: deltas[k]=DIRVEC[k]
    # initial object ids identify mover ids: initial cells of objects with moved colors/positions -> controlled candidates include all ids/colors
    controlled_cands=[]
    # if arm A (local synthesis) uses id/control/color too; all use same selector set but ordering differs
    if arm=='A':
        # per-object local update synthesis: color selector preferred, then instance
        for col in sorted({o['color'] for o in objs0.values()}): controlled_cands.append(('color',col))
        for o in objs0.values(): controlled_cands.append(('id',o['id']))
    else:
        for o in objs0.values(): controlled_cands.append(('id',o['id']))
        for col in sorted({o['color'] for o in objs0.values()}): controlled_cands.append(('color',col))
    # target color changes (door/lamp) identify target objects and open color
    target_changes={}
    for ep in episodes:
        prev=ep.initial
        for obs in ep.observations[1:]:
            if prev.height==obs.height and prev.width==obs.width:
                sh=public_objects(prev)[0]; oh=public_objects(obs)[0]
                prev_colors=set(sh.values()); oh_colors=set(oh.values())
                # persistent target color change: old color disappears globally and new color is globally new
                for pos,c in sh.items():
                    if pos in oh and oh[pos]!=c and c not in oh_colors and oh[pos] not in prev_colors:
                        target_changes.setdefault(pos,set()).add(oh[pos])
            prev=obs
    target_cands=[(i,o) for i,o in objs0.items() if (o['r'],o['c']) in target_changes]
    # click map candidates
    click_maps=[]
    if clicked_maps and all(len(v)==1 for v in clicked_maps.values()):
        mp={k:next(iter(v)) for k,v in clicked_maps.items()}; click_maps=[(True,mp)]
    else:
        # deterministic no-click alternative always; if conflicting click evidence, deterministic candidates fail simulation => UNKNOWN
        click_maps=[(False,{})]
    # push selector candidates: any other object id/color/None
    push_cands=[None]
    for i,o in objs0.items(): push_cands.append(('id',i)); push_cands.append(('color',o['color']))
    # Build rules candidates (bounded)
    rules=[]
    MAX=160
    # Determine possible trigger specs for each target from observed change ticks (use observations only)
    trigger_specs_by_target={}
    for tid,tgt in target_cands:
        specs=[]
        # timer / switch derive using public observations tracking target cell color (static target)
        objs0b,_,markers_b=objects_from_grid(initial0); tgt0=objs0b.get(tid); open_cols=list(target_changes[(tgt['r'],tgt['c'])])
        open_col=open_cols[0]
        # infer change ticks per episode
        ch=[]
        for ep in episodes:
            if tgt['r']>=ep.initial.height or tgt['c']>=ep.initial.width: continue
            for t,obs in enumerate(ep.observations[1:],1):
                if tgt['r']<obs.height and tgt['c']<obs.width and obs.cell(tgt['r'],tgt['c'])==open_col and ep.initial.cell(tgt['r'],tgt['c'])!=open_col:
                    act=ep.actions[t-1]
                    # click-driven color change is explained by the click rule, not switch/timer
                    if act.kind=='click' and (act.row,act.col)==(tgt['r'],tgt['c']): break
                    ch.append((ep,t)); break
        if not ch: continue
        if len({t for ep,t in ch})==1:
            specs.append(('timer',int(ch[0][1])))
        # switch arrival: find tick a non-target cell color moved onto marker cell
        delays={}
        for ep,tchg in ch:
            for spr in markers_b:
                prev_occ=ep.initial.cell(*spr) if (spr[0]<ep.initial.height and spr[1]<ep.initial.width) else EMPTY
                arr=None; arrcol=None
                for t,obs in enumerate(ep.observations[1:],1):
                    if spr[0]<obs.height and spr[1]<obs.width:
                        occ=obs.cell(*spr)
                        if occ not in (EMPTY,MASKED,'switch','wall') and prev_occ in (EMPTY,'switch'): arr=(t,occ)
                        prev_occ=occ
                if arr and tchg>=arr[0]:
                    d=tchg-arr[0]; delays[(spr,arr[1],d)]=delays.get((spr,arr[1],d),0)+1
        if delays:
            (spr,col,d),cnt=max(delays.items(),key=lambda kv:kv[1]); specs.append(('switch',spr,('color',col),int(d)))
        # add no-trigger/click? target changes handled by click rule if clicked; timer/switch specs only
        trigger_specs_by_target[tid]=specs
    def add_rule(ctrl,push,click_en,click_map,trig):
        target,open_col,spec=trig
        r=Rule(controlled=ctrl,deltas=deltas,push=push,click_enabled=click_en,click_map=click_map,arm_note=arm)
        if spec[0]=='timer': r.trigger='timer'; r.timer_tick=spec[1]; r.target=target; r.target_open_color=open_col
        else:
            r.trigger='switch'; r.switch_pos=spec[1]; r.switch_obj=spec[2]; r.delay=spec[3]; r.target=target; r.target_open_color=open_col
        return r
    trig_choices=[(None,None,('none',))]  # placeholder
    real_trigs=[]
    for tid,tgt in target_cands:
        pos=(tgt['r'],tgt['c']); oc=list(target_changes[pos])[0]
        for spec in trigger_specs_by_target.get(tid,[]):
            if spec[0]=='timer': real_trigs.append((tid,oc,spec))
            else: real_trigs.append((tid,oc,spec))
    for ctrl in controlled_cands:
        for push in push_cands:
            for ce,cm in click_maps:
                if real_trigs:
                    for tr in real_trigs:
                        rules.append(add_rule(ctrl,push,ce,cm,tr))
                        if len(rules)>=MAX: break
                else:
                    r=Rule(controlled=ctrl,deltas=deltas,push=push,click_enabled=ce,click_map=cm,arm_note=arm); rules.append(r)
                if len(rules)>=MAX: break
            if len(rules)>=MAX: break
        if len(rules)>=MAX: break
    # If click evidence exists but no target color changes recognized because click toggle target tracked as target changes? target_cands empty for click fixture? clicks change objects -> target_changes nonempty; rules may get trigger specs none -> add rule with click and no trigger should also be included
    if click_maps and not real_trigs:
        for ctrl in controlled_cands:
            for push in push_cands:
                for ce,cm in click_maps:
                    rules.append(Rule(controlled=ctrl,deltas=deltas,push=push,click_enabled=ce,click_map=cm,arm_note=arm))
                    if len(rules)>=MAX: break
                if len(rules)>=MAX: break
            if len(rules)>=MAX: break
    elif click_maps:
        # include click rule + trigger rule already; rules built with ce/cm above when real_trigs
        pass
    # Filter candidates by simulation against every episode observation
    survivors=[]; elim=[]
    for r in rules:
        bad=None
        for ei,ep in enumerate(episodes):
            sim=simulate(r,ep.initial,ep.actions,horizon=len(ep.actions))
            if len(sim)!=len(ep.observations) or any(sim[i].cells!=ep.observations[i].cells for i in range(len(ep.observations))):
                # first mismatch witness
                for i,obs in enumerate(ep.observations):
                    if i>=len(sim) or sim[i].cells!=obs.cells:
                        bad={'episode':ei,'step':i,'pred_hash':sim[i].hash() if i<len(sim) else None,'obs_hash':obs.hash()}; break
                break
        if bad is None: survivors.append(r)
        else: elim.append({'rule':r.describe(),'witness':bad})
    # dedupe descriptors
    seen=set(); uniq=[]
    for r in survivors:
        k=r.describe()
        if k not in seen: seen.add(k); uniq.append(r)
    return uniq,elim
