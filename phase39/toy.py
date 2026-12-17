"""Deterministic object-interaction synthetic worlds for Phase 39 (evaluator side)."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict,Tuple,List,Optional,Any
import random, hashlib, json
from phase37.grid import GridObservation, GridAction, EMPTY, MASKED, UNKNOWN
DIRS={'left':(0,-1),'right':(0,1),'up':(-1,0),'down':(1,0)}
@dataclass
class Obj:
    name:str; color:str; r:int; c:int; kind:str='static'
@dataclass
class World:
    fixture:str; seed:int; height:int=7; width:int=7; objects:Dict[str,Obj]=field(default_factory=dict)
    walls:set=field(default_factory=set); markers:Dict[Tuple[int,int],str]=field(default_factory=dict)
    switch:Optional[Tuple[int,int]]=None; door:Optional[str]=None; trigger:str='none'; delay:int=0; timer_tick:int=0
    stochastic:bool=False; rng_seed:int=0; tick:int=0; episode:int=0; pending:List[Tuple[int,str]]=field(default_factory=list)
    def clone(self):
        import copy
        return copy.deepcopy(self)
    def reset(self):
        self.tick=0; self.episode+=1; self.pending=[]
        r=random.Random(self.rng_seed+self.episode*991)
        # reset object pos/colors to initial from fields initial_objects
        if hasattr(self,'initial_objects'): self.objects={k:Obj(v.name,v.color,v.r,v.c,v.kind) for k,v in self.initial_objects.items()}
    def observe(self):
        rows=[[EMPTY for _ in range(self.width)] for _ in range(self.height)]
        for (r,c),m in self.markers.items():
            if 0<=r<self.height and 0<=c<self.width: rows[r][c]=m
        for (r,c) in self.walls:
            if 0<=r<self.height and 0<=c<self.width: rows[r][c]='wall'
        for o in self.objects.values(): rows[o.r][o.c]=o.color
        return GridObservation.from_rows(rows)
    def occupied_cells(self,exclude=None):
        return {(o.r,o.c):o for o in self.objects.values() if o.name!=exclude}
    def _move_object(self,obj,dr,dc,other_occ):
        nr,nc=obj.r+dr,obj.c+dc
        if not (0<=nr<self.height and 0<=nc<self.width): return False
        if (nr,nc) in self.walls: return False
        if (nr,nc) in other_occ: return False
        obj.r,obj.c=nr,nc; return True
    def _trigger_switch(self):
        if self.switch:
            obj=next((o for o in self.objects.values() if o.kind=='crate'),None)
            if obj and (obj.r,obj.c)==self.switch:
                if self.trigger=='switch': self.pending.append((self.tick+self.delay,self.door))
                return True
        return False
    def step(self,action:GridAction):
        self.tick+=1
        # scheduled switch/delayed events happen according to update order (delay from trigger tick)
        # process old pending due events before action? Explicit: trigger at tick t with delay d opens at tick t+d after action; d>=1 opens later, d=0 same tick.
        triggered_now=False
        if action.kind.startswith('move_'):
            name=action.kind[5:]; dr,dc=DIRS[name]; player=next((o for o in self.objects.values() if o.kind=='player'),None)
            if player:
                occ=self.occupied_cells(exclude=player.name); nr,nc=player.r+dr,player.c+dc
                if 0<=nr<self.height and 0<=nc<self.width and (nr,nc) not in self.walls:
                    if (nr,nc) in occ:
                        other=occ[(nr,nc)]
                        if other.kind=='crate' and getattr(self,'push_enabled',True):
                            br,bc=nr+dr,nc+dc
                            if 0<=br<self.height and 0<=bc<self.width and (br,bc) not in self.walls and (br,bc) not in self.occupied_cells(exclude=other.name):
                                other.r,other.c=br,bc; player.r,player.c=nr,nc
                                if self.switch and (br,bc)==self.switch:
                                    if self.trigger=='switch': self.pending.append((self.tick+self.delay,self.door))
                                    triggered_now=True
                                    if self.stochastic and self.trigger!='timer':
                                        # random extra delay 0..1 from hidden stochastic draw
                                        d=random.Random(self.rng_seed+self.tick).choice([0,1]); self.pending[-1]=(self.tick+self.delay+d,self.door)
                            # blocked: no movement
                        else:
                            pass
                    else:
                        player.r,player.c=nr,nc
        elif action.kind=='click':
            r,c=action.row,action.col
            occ={ (o.r,o.c):o for o in self.objects.values() }
            o=occ.get((r,c))
            if o and getattr(self,'click_toggle',False):
                if self.stochastic:
                    o.color=random.Random(self.rng_seed*131+self.tick*17).choice(['on','off'])
                else:
                    mp=getattr(self,'click_colors',{})
                    if o.color in mp: o.color=mp[o.color]
                    else: o.color='on' if o.color!='on' else 'off'
        # timer absolute tick (opens door at fixed tick independent of contact); can happen on noop/any action
        if self.trigger=='timer' and self.tick==self.timer_tick and self.door:
            self.pending.append((self.tick,self.door))
        # apply due pending events at end of tick (after movement/click)
        keep=[]
        for due,name in self.pending:
            if self.tick>=due:
                if self.door and name in self.objects:
                    self.objects[name].color=getattr(self,'door_open_color','open')
            else: keep.append((due,name))
        self.pending=keep
        return self.observe()
def _make_world(fixture,seed,split_index=0):
    r=random.Random(seed*1000003+sum(map(ord,fixture))+split_index*7919)
    W=World(fixture=fixture,seed=seed)
    pc=r.choice(['blue','teal','cyan']); dc=r.choice(['red','orange','yellow']); cc=r.choice(['brown','purple','red']); doorc=r.choice(['door_closed','gate']); openc='open'
    # choose wall floor variants
    if fixture=='selective':
        W.objects={'player':Obj('player',pc,3,1,'player'),'distractor':Obj('distractor',dc,1,3,'static')}
    elif fixture=='same_color':
        W.objects={'player':Obj('player','blue',3,1,'player'),'distractor':Obj('distractor','blue',1,3,'static')}
    elif fixture in ('push_free','push_blocked'):
        W.objects={'player':Obj('player',pc,3,1,'player'),'crate':Obj('crate',cc,3,2,'crate')}
        if fixture=='push_blocked': W.walls.add((3,3))
    elif fixture in ('switch_delay','timer','update_order','composition','stochastic'):
        W.objects={'player':Obj('player',pc,3,1,'player'),'crate':Obj('crate',cc,3,2,'crate'),'door':Obj('door',doorc,5,5,'door')}
        W.switch=(3,3); W.markers[(3,3)]='switch'; W.walls.add((3,4)); W.door='door'; W.door_open_color=openc
        if fixture=='switch_delay': W.trigger='switch'; W.delay=r.choice([1,2,3])
        elif fixture=='timer': W.trigger='timer'; W.timer_tick=r.choice([5,6,7,8])
        elif fixture=='update_order': W.trigger='switch'; W.delay=r.choice([1,2])
        elif fixture=='composition':
            W.trigger='switch'; W.delay=r.choice([1,2]); W.objects['lamp']=Obj('lamp','off',1,1,'lamp'); W.click_toggle=True; W.click_colors={'off':'on','on':'off'}
        elif fixture=='stochastic':
            W.trigger='switch'; W.delay=1; W.stochastic=True; W.objects['lamp']=Obj('lamp','off',1,1,'lamp'); W.click_toggle=True; W.click_colors={'off':'on','on':'off'}
    elif fixture=='click_toggle':
        W.objects={'player':Obj('player',pc,4,4,'player'),'lamp':Obj('lamp','off',2,2,'lamp')}; W.click_toggle=True; W.click_colors={'off':'on','on':'off'}
    W.initial_objects={k:Obj(v.name,v.color,v.r,v.c,v.kind) for k,v in W.objects.items()}
    W.rng_seed=r.randint(1,100000); return W
FIXTURES=['selective','same_color','push_free','push_blocked','switch_delay','timer','update_order','click_toggle','composition','stochastic']
def generate(fixture,count,seed_offset=0):
    return [_make_world(fixture,i+seed_offset) for i in range(count)]
def public_objects(grid:GridObservation):
    objs={}; walls=set(); markers={}
    for r in range(grid.height):
        for c in range(grid.width):
            v=grid.cells[r][c]
            if v in (EMPTY,UNKNOWN,MASKED): continue
            if v=='wall': walls.add((r,c))
            elif v=='switch': markers[(r,c)]='switch'
            else: objs[(r,c)]=v
    return objs,walls,markers
def explore_actions(grid:GridObservation,max_len=20):
    objs,_,_=public_objects(grid); coords=sorted(objs.keys()); empty=(6,6) if grid.cell(6,6)==EMPTY else (6,5)
    acts=[GridAction.move('right'),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.move('left'),GridAction.move('right'),GridAction.move('up'),GridAction.move('down')]
    if coords: acts.append(GridAction.click(*coords[0]))
    acts.append(GridAction.click(*empty)); acts.append(GridAction.noop())
    if coords: acts.append(GridAction.click(*coords[0]))
    acts += [GridAction.noop(),GridAction.noop(),GridAction.move('up'),GridAction.move('left'),GridAction.move('down'),GridAction.move('right'),GridAction.noop(),GridAction.noop()]
    return acts[:max_len]
def paired_interventions(w:World,init:GridObservation):
    """(positive/central intervention, negative/control intervention), each list[GridAction], evaluated object-level exact through steps."""
    # Generic sequences aligned to fixture layout: push right (trigger) or avoid push; click occupied/empty; updates/waits.
    pos=[GridAction.move('right'),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop()]
    neg=[GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop()]
    fx=w.fixture
    if fx in ('selective','same_color'):
        pos=[GridAction.move('right'),GridAction.move('down'),GridAction.move('left'),GridAction.noop()]
        neg=[GridAction.move('left'),GridAction.move('up'),GridAction.noop(),GridAction.noop()]
    elif fx in ('push_free','push_blocked'):
        pos=[GridAction.move('right'),GridAction.noop(),GridAction.move('left'),GridAction.move('right')]
        neg=[GridAction.move('left'),GridAction.move('right'),GridAction.noop(),GridAction.noop()]
    elif fx in ('switch_delay','update_order','composition','stochastic'):
        pos=[GridAction.move('right'),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop()]
        neg=[GridAction.move('left'),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop()]
    elif fx=='timer':
        # vary activation timing/no contact relative to independent clock
        pos=[GridAction.noop(),GridAction.noop(),GridAction.move('right'),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop()]
        neg=[GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop()]
    elif fx=='click_toggle':
        # click occupied lamp vs empty cell
        lamp=w.objects.get('lamp'); lr,lc=(lamp.r,lamp.c) if lamp else (2,2)
        pos=[GridAction.click(lr,lc),GridAction.noop(),GridAction.noop()]
        neg=[GridAction.click(0,0),GridAction.noop(),GridAction.noop()]
    return pos,neg
def rollout(w:World,actions,horizon=80):
    e=w.clone(); e.reset(); obs=[e.observe()]
    seq=list(actions)+[GridAction.noop()]*max(0,horizon-len(actions))
    for a in seq[:horizon]: obs.append(e.step(a))
    return obs
