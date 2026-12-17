"""Phase41 synthetic surprise-recovery experiment. Learner sees public grids+actions only."""
from __future__ import annotations
import copy, hashlib, json, math, random, time
from dataclasses import dataclass, asdict
from collections import Counter, defaultdict
from phase37.grid import GridObservation, GridAction, EMPTY, MASKED
DIRS={'left':(0,-1),'right':(0,1),'up':(-1,0),'down':(1,0)}
BASE_WORDS=['blue','green','orange','purple','teal','red','gold','cyan']
H=W=6; BUDGET=100

def comps(grid):
    seen=set(); out=[]; idx=0
    for r in range(grid.height):
        for c in range(grid.width):
            v=grid.cells[r][c]
            if v in (EMPTY,'switch','wall',MASKED) or (r,c) in seen: continue
            q=[(r,c)]; seen.add((r,c)); cells=[]
            while q:
                x,y=q.pop(); cells.append((x,y))
                for d in ((1,0),(-1,0),(0,1),(0,-1)):
                    nx,ny=x+d[0],y+d[1]
                    if 0<=nx<grid.height and 0<=ny<grid.width and (nx,ny) not in seen and grid.cells[nx][ny]==v:
                        seen.add((nx,ny)); q.append((nx,ny))
            out.append({'id':idx,'color':v,'cells':tuple(sorted(cells)),'origin':min(cells)}); idx+=1
    return out

def snap(objs,grid):
    rows=[[EMPTY]*grid.width for _ in range(grid.height)]
    for r in range(grid.height):
        for c in range(grid.width):
            if grid.cells[r][c] in ('switch','wall'): rows[r][c]=grid.cells[r][c]
    for o in objs:
        for r,c in o['cells']: rows[r][c]=o['color']
    return GridObservation.from_rows(rows)

@dataclass(frozen=True)
class Rule:
    selector: tuple  # ('all',None)|('color',c)|('instance',anchor)|('last_clicked',init_anchor)|('clicked_target',None)
    trigger: str='none'; delay: int=0; timer_tick: int=0; target: tuple=None; open_color: str=None; switch_pos: tuple=None
    note: str=''
    def key(self): return (self.selector,self.trigger,self.delay,self.timer_tick,self.target,self.open_color,self.switch_pos)

def simulate(rule, initial, actions):
    objs=comps(initial); selected=None
    if rule.selector[0]=='last_clicked': selected=rule.selector[1]
    pending=[]; out=[initial]; tick=0
    markers=[(r,c) for r in range(initial.height) for c in range(initial.width) if initial.cells[r][c]=='switch']
    walls={(r,c) for r in range(initial.height) for c in range(initial.width) if initial.cells[r][c]=='wall'}
    def owner(r,c):
        for o in objs:
            if (r,c) in o['cells']: return o
        return None
    for a in actions:
        tick+=1
        if a.kind.startswith('move_'):
            dr,dc=DIRS[a.kind[5:]]; kind,val=rule.selector
            if kind=='all': ctrl=[o for o in objs]
            elif kind=='color': ctrl=[o for o in objs if o['color']==val]
            elif kind=='instance': ctrl=[o for o in objs if o['origin']==val]
            elif kind in ('last_clicked','clicked_target'):
                ctrl=[o for o in objs if o['origin']==selected] if selected is not None else []
            else: ctrl=[]
            for o in ctrl:
                newc=tuple((r+dr,c+dc) for r,c in o['cells'])
                blocked=False
                for r,c in newc:
                    if not(0<=r<initial.height and 0<=c<initial.width) or (r,c) in walls: blocked=True; break
                    own=owner(r,c)
                    if own is not None and own['id']!=o['id']: blocked=True; break
                if not blocked:
                    o['cells']=newc; o['origin']=min(newc)
                    for sp in markers:
                        if sp in newc and rule.trigger=='switch' and sp==rule.switch_pos:
                            pending.append((tick+rule.delay,rule.target,rule.open_color))
        elif a.kind=='click':
            o=owner(a.row,a.col)
            if o is not None and rule.selector[0] in ('last_clicked','clicked_target'): selected=o['origin']
        if rule.trigger=='timer' and tick==rule.timer_tick:
            pending.append((tick,rule.target,rule.open_color))
        keep=[]
        for due,target,openc in pending:
            if tick>=due:
                for o in objs:
                    if o['origin']==target: o['color']=openc
            else: keep.append((due,target,openc))
        pending=keep; out.append(snap(objs,initial))
    return out

def infer_triggers(initial,actions,observations):
    """Public evidence trigger hypotheses (target color change not explained by movement/click)."""
    specs=[]
    for o in comps(initial):
        anchor=o['origin']; cells=o['cells']; old=o['color']; tchg=None; newc=None
        for t,g in enumerate(observations[1:],1):
            cols={g.cells[r][c] for r,c in cells if r<g.height and c<g.width}
            if len(cols)==1 and next(iter(cols)) not in (old,EMPTY,MASKED,'switch','wall'):
                tchg=t; newc=next(iter(cols)); break
        if tchg is None: continue
        specs.append(('timer',tchg,tchg,anchor,newc,None))
        # switch marker arrival tick
        markers=[(r,c) for r in range(initial.height) for c in range(initial.width) if initial.cells[r][c]=='switch']
        for sp in markers:
            arr=None
            for t,g in enumerate(observations[1:],1):
                prev=initial.cells[sp[0]][sp[1]] if t==1 else observations[t-1].cells[sp[0]][sp[1]]
                v=g.cells[sp[0]][sp[1]]
                if v not in (EMPTY,MASKED,'switch','wall') and prev=='switch': arr=t; break
            if arr is not None and tchg>=arr: specs.append(('switch',tchg-arr,0,anchor,newc,sp))
    # dedup
    out=[]
    for s in specs:
        if s not in out: out.append(s)
    return out

def rules_all(initial,actions,observations,include_click_memory=True,trigger=True):
    anchors=[o['origin'] for o in comps(initial)]; colors=sorted({o['color'] for o in comps(initial)})
    sels=[('all',None)]+[('color',c) for c in colors]+[('instance',a) for a in anchors]
    if include_click_memory:
        sels += [('last_clicked',a) for a in anchors]+[('clicked_target',None)]
    trigs=[('none',)]
    if trigger:
        trigs += [('infer',s) for s in infer_triggers(initial,actions,observations)]
        markers=[(r,c) for r in range(initial.height) for c in range(initial.width) if initial.cells[r][c]=='switch']
        doors=[o['origin'] for o in comps(initial) if o['color']=='door']
        if markers and doors:
            for sp in markers:
                for dl in (1,2,3):
                    tr=('switch',dl,0,doors[0],'open',sp)
                    if ('infer',tr) not in trigs: trigs.append(('infer',tr))
            for tk in range(1,6):
                tr=('timer',0,tk,doors[0],'open',None)
                if ('infer',tr) not in trigs: trigs.append(('infer',tr))
    out=[]
    for sel in sels:
        for tr in trigs:
            if tr[0]=='none': out.append(Rule(sel))
            else:
                kind,delay,tick,target,open_color,sp=tr[1]
                out.append(Rule(sel,trigger=kind,delay=delay,timer_tick=tick,target=target,open_color=open_color,switch_pos=sp))
    return out

def filter_rules(rules,initial,actions,observations):
    surv=[]; elim=[]
    for r in rules:
        sim=simulate(r,initial,actions)
        if len(sim)==len(observations) and all(a.cells==b.cells for a,b in zip(sim,observations)): surv.append(r)
        else: elim.append(r)
    # dedupe behaviorally identical prediction keys next-action/all future? keep distinct rules
    seen=set(); uniq=[]
    for r in surv:
        if r.key() not in seen: seen.add(r.key()); uniq.append(r)
    return uniq,elim

def behavior_groups(rules,initial,history,experiment):
    groups=defaultdict(list)
    for r in rules:
        try: sim=simulate(r,initial,history+experiment)
        except Exception: sim=[]
        sig=tuple(g.hash() for g in sim[len(history):])
        groups[sig].append(r)
    return groups

def candidate_experiments(initial,history):
    # current object positions from last observation simulated by truth unavailable; use initial approximate + clicks fixed? Derive click cells from initial anchors (static/controlled may move).
    anchors=[o['origin'] for o in comps(initial)]
    acts=[GridAction.move(d) for d in ('left','right','up','down')]+[GridAction.click(r,c) for r,c in anchors[:2]]
    seqs=[]
    for a in acts: seqs.append([a])
    for a in acts:
        for b in acts: seqs.append([a,b])
    return seqs

# Phase34-style selector: maximize behavior classes separated per action cost (existing selector translation)
def select_phase34(pool,initial,history,remaining):
    best=None; logs=[]
    for exp in candidate_experiments(initial,history):
        if len(exp)>remaining: continue
        groups=behavior_groups(pool,initial,history,exp); distinct=len(groups)
        if distinct<=1: continue
        key=(distinct-1, -len(exp))
        logs.append({'exp':[a.text for a in exp],'distinct':distinct,'cost':len(exp)})
        if best is None or key>best[0]: best=(key,exp,groups,'phase34_max_classes')
    return best,logs

# Bongard-Lipson disagreement selector: balanced entropy of prediction groups before execution
def select_disagreement(pool,initial,history,remaining):
    best=None; logs=[]
    for exp in candidate_experiments(initial,history):
        if len(exp)>remaining: continue
        groups=behavior_groups(pool,initial,history,exp); distinct=len(groups)
        if distinct<=1: continue
        tot=sum(len(v) for v in groups.values()); ent=-sum((len(v)/tot)*math.log2(len(v)/tot) for v in groups.values())
        key=(round(ent,6),distinct,-len(exp))
        logs.append({'exp':[a.text for a in exp],'distinct':distinct,'entropy':round(ent,6),'cost':len(exp)})
        if best is None or key>best[0]: best=(key,exp,groups,'disagreement_entropy')
    return best,logs

def frozen_phase40_select(pool,initial,history,remaining):
    # Frozen Phase40 probe list translated to synthetic action interface; no click+move coupling
    anchors=[o['origin'] for o in comps(initial)]
    click=[GridAction.click(*anchors[0])] if anchors else []
    cands=[('no_contact_wait',[GridAction.noop()]*5),('click_wait',click+[GridAction.noop()]*3),('move_cycle',[GridAction.move('left'),GridAction.move('right'),GridAction.move('up'),GridAction.move('down')]),('delayed_move',[GridAction.noop(),GridAction.noop(),GridAction.move('right'),GridAction.noop(),GridAction.noop()])]
    best=None; logs=[]
    for name,exp in cands:
        if len(exp)>remaining: continue
        groups=behavior_groups(pool,initial,history,exp); distinct=len(groups)
        logs.append({'probe':name,'distinct':distinct,'cost':len(exp)})
        timing=1 if name in ('no_contact_wait','delayed_move') else 0
        key=(distinct,timing,-len(exp))
        if distinct>1 and (best is None or key>best[0]): best=(key,exp,groups,name)
    return best,logs

# ---------- worlds ----------
def board(cells,markers=()):
    rows=[[EMPTY]*W for _ in range(H)]
    for r,c in markers: rows[r][c]='switch'
    for (r,c),v in cells.items(): rows[r][c]=v
    return GridObservation.from_rows(rows)

def rand_word(rng,exclude=()):
    opts=[w for w in BASE_WORDS if w not in exclude]; return rng.choice(opts)

def make_pair(kind,seed):
    rng=random.Random(seed*7919+sum(map(ord,kind)))
    c1=rand_word(rng); c2=rand_word(rng,exclude=(c1,))
    # positions
    if kind=='switch_timer':
        r=rng.randrange(1,H-1); c=rng.randrange(3,W-1)
        init=board({(r,c):c1,(H-1,0):'door'},markers=[(r,c-2)]); crate=(r,c); switch=(r,c-2); door=(H-1,0)
        fresh_r=rng.randrange(1,H-1); fresh_c=rng.randrange(3,W-1)
        fresh=board({(fresh_r,fresh_c):c1,(0,W-1):'door'},markers=[(fresh_r,fresh_c-2)])
        q=[GridAction.noop()]*5; htruth=True
        w1={'kind':kind,'rule':Rule(('color',c1),trigger='switch',delay=2,target=door,open_color='open',switch_pos=switch),'initial':init,'htruth':True}
        w2={'kind':kind,'rule':Rule(('color',c1),trigger='timer',timer_tick=3,target=door,open_color='open'),'initial':init}
        return {'pair_id':f'{kind}_dev' if seed<2000 else f'{kind}_sealed','kind':kind,'seed':seed,'initial':init,'fresh':fresh,'query':q,'worlds':[w1,w2]}
    if kind=='selection_blocked':
        r=rng.randrange(1,H-1); c=rng.randrange(2,W-1)  # red at c-1, blue at c; c-2 free
        init=board({(r,c-1):c2,(r,c):c1}); fresh_r=rng.randrange(1,H-1); fresh_c=rng.randrange(2,W-1)
        fresh=board({(fresh_r,fresh_c-1):c2,(fresh_r,fresh_c):c1})
        q=[GridAction.click(fresh_r,fresh_c-1),GridAction.move('left')]
        # initial action left: blue blocked by red; last_clicked initial blue vs color blue both no movement
        w1={'kind':kind,'rule':Rule(('last_clicked',(r,c))),'initial':init}; w2={'kind':kind,'rule':Rule(('color',c1)),'initial':init}
        return {'pair_id':f'{kind}_dev' if seed<2000 else f'{kind}_sealed','kind':kind,'seed':seed,'initial':init,'fresh':fresh,'query':q,'worlds':[w1,w2]}
    # simple two-piece pairs
    # choose positions not adjacent to avoid immediate collision except blocked handled
    cells={(rng.randrange(1,H-1),rng.randrange(1,W-1)):c1 for _ in range(1)}
    p1=next(iter(cells))
    while True:
        p2=(rng.randrange(1,H-1),rng.randrange(1,W-1))
        if p2!=p1 and abs(p2[0]-p1[0])+abs(p2[1]-p1[1])>1: break
    if kind=='instance_last': cells={p1:c1,p2:c1}; q=[GridAction.click(*p2),GridAction.move('left')]
    else: cells={p1:c1,p2:c2}; q=[GridAction.click(*p2),GridAction.move('left')]
    init=board(cells)
    # fresh layout
    f1=(rng.randrange(1,H-1),rng.randrange(1,W-1)); f2=(rng.randrange(1,H-1),rng.randrange(1,W-1))
    while f2==f1 or abs(f2[0]-f1[0])+abs(f2[1]-f1[1])<=1: f2=(rng.randrange(1,H-1),rng.randrange(1,W-1))
    fcells={f1:c1,f2:(c1 if kind=='instance_last' else c2)}
    fresh=board(fcells); q=[GridAction.click(*f2),GridAction.move('left')]
    if kind in ('color_last','instance_last'):
        w1={'kind':kind,'rule':Rule(('instance',p1) if kind=='instance_last' else ('color',c1)),'initial':init}
        w2={'kind':kind,'rule':Rule(('last_clicked',p1)),'initial':init}
        return {'pair_id':f'{kind}_dev' if seed<2000 else f'{kind}_sealed','kind':kind,'seed':seed,'initial':init,'fresh':fresh,'query':q,'worlds':[w1,w2]}
    if kind=='stochastic':
        # world1 deterministic color; world2 noisy: first move instead selects other piece (observed anomaly)
        w1={'kind':kind,'rule':Rule(('color',c1)),'initial':init}
        w2={'kind':kind,'rule':Rule(('color',c1)),'initial':init,'noise_first':True,'p1':p1,'p2':p2}
        return {'pair_id':f'{kind}_dev' if seed<2000 else f'{kind}_sealed','kind':kind,'seed':seed,'initial':init,'fresh':fresh,'query':q,'worlds':[w1,w2]}
    # outside language: first left swaps colors of both pieces
    w1={'kind':kind,'rule':Rule(('none',None)),'initial':init,'swap':True}; w2={'kind':kind,'rule':Rule(('none',None)),'initial':init,'swap':True}
    return {'pair_id':f'{kind}_dev' if seed<2000 else f'{kind}_sealed','kind':kind,'seed':seed,'initial':init,'fresh':fresh,'query':q,'worlds':[w1,w2]}

KINDS=['color_last','instance_last','selection_blocked','switch_timer','stochastic','outside']

def truth_step(world,grid,action):
    # use truth rule except special stochastic/outside controls
    if world.get('swap'):
        objs=comps(grid); rows=[list(r) for r in grid.cells]
        if action.kind=='move_left' and len(objs)>=2:
            cols=[o['color'] for o in objs]
            if cols[0]!=cols[1]:
                for o,nc in zip(objs,[cols[1],cols[0]]):
                    for r,c in o['cells']: rows[r][c]=nc
        return GridObservation.from_rows(rows)
    if world.get('noise_first'):
        # first left moves other piece (p2) instead of c1
        return simulate(Rule(('instance',world['p2'])),grid,[action])[-1]
    return simulate(world['rule'],grid,[action])[-1]

def truth_run(world,initial,actions):
    if world.get('swap'):
        cur=initial
        for a in actions: cur=truth_step(world,cur,a)
        return cur
    if world.get('noise_first') and actions:
        cur=simulate(Rule(('instance',world['p2'])),initial,[actions[0]])[-1]
        if len(actions)>1: cur=simulate(world['rule'],cur,actions[1:])[-1]
        return cur
    return simulate(world['rule'],initial,actions)[-1]

def explore_world(pair,world,arm,seed):
    initial=world['initial']; history=[]; obs=[initial]; used=0; log=[]; pool=[]; gen_log=[]
    def step(action):
        nonlocal used
        history.append(action); used+=1
        ng=truth_run(world,initial,history); obs.append(ng); return ng
    # shared surprise: first legal action left
    step(GridAction.move('left'))
    correct_witness={'tick':1,'action':'left','predicted':'all objects move','observed':'only moved object(s) changed'}
    # baseline generator / EMPA / Bongard generation
    def generate(init=True):
        nonlocal pool
        if arm=='baseline':
            rules=rules_all(initial,history,obs,include_click_memory=False,trigger=True); pool,elim=filter_rules(rules,initial,history,obs)
        elif arm in ('A','C'):
            # EMPA targeted revisions: selectors referencing moved/stayed colors/instances and last_clicked/clicked_target; triggers inferred
            allr=rules_all(initial,history,obs,include_click_memory=True,trigger=True)
            # targeted: color/instance of objects that moved in first mismatch + last_clicked/clicked target; fallback all if empty
            moved=set()
            for r in range(initial.height):
                for c in range(initial.width):
                    if initial.cells[r][c]!=EMPTY and obs[1].cells[r][c]!=initial.cells[r][c]: moved.add(initial.cells[r][c])
            targeted=[r for r in allr if (r.selector[0] in ('last_clicked','clicked_target') or (r.selector[0] in ('color','instance') ) )]
            pool,elim=filter_rules(targeted,initial,history,obs); gen_log.append({'generated':len(targeted),'truncated':0,'survivors':len(pool),'eliminated':len(elim),'kind':'targeted_EMPA_revision'})
        else:
            allr=rules_all(initial,history,obs,include_click_memory=True,trigger=True)
            # population cap 16 diverse (first per selector family/trigger)
            seen=set(); pop=[]
            for r in allr:
                k=(r.selector[0],r.trigger,r.selector)
                if k in seen: continue
                seen.add(k); pop.append(r)
                if len(pop)>=16: break
            pool,elim=filter_rules(pop,initial,history,obs); gen_log.append({'generated':len(allr),'population_cap':16,'truncated':max(0,len(allr)-16),'survivors':len(pool),'eliminated':len(elim),'kind':'population_replacement_mutation'})
    generate()
    initial_pool_keys=[list(r.key()) for r in pool]; truth_key=list(world['rule'].key()) if world.get('rule') else None
    correct_rival_in_initial_pool=any(list(r.key())==truth_key for r in pool) if truth_key else False
    first_correct_actions=used if correct_rival_in_initial_pool else None
    # surprise? if pool empty, targeted/population already generated; for baseline no lastclicked
    probes=[]; unknown=False
    max_rounds=3
    for rnd in range(max_rounds):
        if used>=BUDGET or not pool: break
        remaining=BUDGET-used
        if arm in ('A','B'):
            best,logs=select_phase34(pool,initial,history,remaining)
        elif arm in ('C','D'):
            best,logs=select_disagreement(pool,initial,history,remaining)
        else:
            best,logs=frozen_phase40_select(pool,initial,history,remaining)
        if best is None: break
        key,exp,groups,name=best
        predicted_groups=[[r.key() for r in g] for g in groups.values()]
        before=len(pool); chosen=[a.text for a in exp]
        for a in exp:
            if used>=BUDGET: break
            step(a)
        probes.append({'round':rnd+1,'selector':name,'experiment':chosen,'cost':len(exp),'predicted_distinct_groups_before':len(groups),'predicted_groups_before':predicted_groups,'pool_before':before,'action_spent':used})
        gen_log.append({'event':'probe_executed','round':rnd+1,'candidate_logs':logs[:12]})
        # update pool replay all evidence
        if arm=='baseline': pool,elim=filter_rules(rules_all(initial,history,obs,include_click_memory=False,trigger=True),initial,history,obs)
        elif arm in ('A','C'): pool,elim=filter_rules(rules_all(initial,history,obs,include_click_memory=True,trigger=True),initial,history,obs)
        else:
            # population replacements from same allowed primitives + mutations on empty
            allr=rules_all(initial,history,obs,include_click_memory=True,trigger=True); seen=set(); pop=[]
            for r in allr:
                k=(r.selector[0],r.trigger,r.selector)
                if k in seen: continue
                seen.add(k); pop.append(r)
                if len(pop)>=16: break
            pool,elim=filter_rules(pop,initial,history,obs)
            gen_log.append({'event':'population_updated','survivors':len(pool),'truncated':max(0,len(allr)-16)})
    # heldout prediction on fresh board: need select surviving model; require unique exact predicted fresh trajectory? prediction outcome from each survivor
    preds=[]
    for r in pool:
        try: sim=simulate(r,pair['fresh'],pair['query'])
        except Exception: sim=[]
        if sim: preds.append((r,sim[-1]))
    # unique prediction across surviving models
    out_set={g.hash() for _,g in preds}
    first_correct=used if (first_correct_actions is not None) else None
    correct_rival_final=any(list(r.key())==truth_key for r in pool) if truth_key else False
    if pool and len(out_set)==1: status='PREDICTED'; pred=preds[0][1]; pred_desc=preds[0][0].key()
    elif not pool: status='UNKNOWN'; pred=None; pred_desc=None
    else: status='UNKNOWN'; pred=None; pred_desc=None
    # truth fresh
    truth=truth_run(world,pair['fresh'],pair['query'])
    correct=bool(status=='PREDICTED' and pred is not None and pred.cells==truth.cells)
    return {'pair_id':pair['pair_id'],'kind':pair['kind'],'seed':pair['seed'],'arm':arm,'world_index':world.get('idx',0),'actions_used':used,'status':status,'correct_heldout':correct,'abstained':status=='UNKNOWN','pool_after':len(pool),'survivor_rules':[list(r.key()) for r in pool[:8]],'prediction_rule':list(pred_desc) if pred_desc else None,'truth_hash':truth.hash(),'prediction_hash':pred.hash() if pred is not None else None,'probes':probes,'generation_log':gen_log,'history':[a.text for a in history],'initial_hash':initial.hash(),'first_correct_actions':first_correct,'correct_rival_in_initial_pool':correct_rival_in_initial_pool,'correct_rival_final_pool':correct_rival_final,'initial_pool_keys':initial_pool_keys}

def run_main(seed_base,out_path,arms=('baseline','A','B','C','D')):
    rows=[]; pairs=[]
    for i,k in enumerate(KINDS):
        p=make_pair(k,seed_base+i*37); pairs.append({'pair_id':p['pair_id'],'kind':k,'seed':p['seed'],'initial_hash':p['initial'].hash(),'query':[a.text for a in p['query']]})
        for wi,w in enumerate(p['worlds']):
            w['idx']=wi
            for arm in arms:
                t0=time.time(); r=explore_world(p,w,arm,p['seed']); r['wall_s']=round(time.time()-t0,5); rows.append(r)
    # pair metrics
    byp=defaultdict(dict)
    for r in rows: byp[r['pair_id']].setdefault(r['arm'],[]).append(r)
    pair_metrics={}
    for arm in arms:
        both=0; anyc=0; abst=0; pairs_out=[]
        for pid,d in byp.items():
            rr=d.get(arm,[]); ok=len(rr)==2 and all(x['correct_heldout'] for x in rr)
            both+=int(ok); anyc+=int(any(x['correct_heldout'] for x in rr)); abst+=int(all(x['abstained'] for x in rr))
            pairs_out.append({'pair_id':pid,'both_correct':ok,'worlds':[(x['status'],x['correct_heldout'],x['actions_used']) for x in rr]})
        pair_metrics[arm]={'pairs':len(byp),'both_correct':both,'any_correct':anyc,'both_abstained':abst,'details':pairs_out}
    out={'schema':'phase41_synthetic_v1','seed_base':seed_base,'budget':BUDGET,'arms':list(arms),'pairs':pairs,'rows':rows,'pair_metrics':pair_metrics}
    with open(out_path,'w') as f: json.dump(out,f,indent=1,default=str)
    return out
