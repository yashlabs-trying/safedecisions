"""Local-effect rule learner: score candidate color-mover rules on controlled/target cells, ignoring unrelated board changes."""
from __future__ import annotations
from phase40.c_bridge import CRule,simulate_bridge,DIRS,_moved_color_delta

def _colors(g):
    return sorted({g.cells[r][c] for r in range(g.height) for c in range(g.width) if g.cells[r][c] not in ('<empty>','<masked>','wall','switch')})
def _delta_map(episodes,col):
    dm={k:DIRS[k] for k in DIRS}
    for ep in episodes:
        prev=ep.initial
        for a,after in zip(ep.actions,ep.observations[1:]):
            if a.kind.startswith('move_'):
                ds=_moved_color_delta(prev,after,col); ds=ds-{(0,0)} if len(ds)>1 else ds
                if len(ds)==1: dm[a.kind[5:]]=next(iter(ds))
            prev=after
    return dm
def _local_ok(rule,before,action,after,ignore_other=True):
    try: pred=simulate_bridge(rule,before,[action],horizon=1)[-1]
    except Exception: return False,0,0
    if action.kind=='click': return True,0,0
    ctrl=rule.controlled[1] if rule.controlled[0]=='color' else None
    if ctrl is None: return False,0,0
    cells=[]
    for r in range(before.height):
        for c in range(before.width):
            vals={before.cells[r][c],after.cells[r][c],pred.cells[r][c]}
            if ctrl in vals or (getattr(rule,'contact_target_color',None) in vals): cells.append((r,c))
    if not cells: return True,0,0
    ok=all(pred.cells[r][c]==after.cells[r][c] for r,c in cells)
    # local coverage: how many controlled cells actions predicted match actual among controlled/target relevant
    corr=sum(1 for r,c in cells if pred.cells[r][c]==after.cells[r][c])
    return ok,corr,len(cells)
def local_fit(episodes,max_rules=400):
    if not episodes: return [],[]
    init=episodes[0].initial; cols=_colors(init); cands=[]; seen=set()
    for col in cols:
        bases=[DIRS, _delta_map(episodes,col), {k:(0,0) for k in DIRS}]
        for dm in bases:
            r=CRule(controlled=('color',col),deltas=dict(dm))
            # contact overlap variants for every other visible color
            variants=[r]
            import copy
            for t in cols:
                if t!=col:
                    nr=copy.copy(r); nr.contact_overlap=True; nr.contact_target_color=t; variants.append(nr)
            for v in variants:
                k=v.describe()
                if k not in seen and len(cands)<max_rules: seen.add(k); cands.append(v)
    surv=[]; elim=[]; score={}
    for r in cands:
        good=True; score_local=[0,0]; whole=0; total=0
        for ep in episodes:
            prev=ep.initial
            for a,after in zip(ep.actions,ep.observations[1:]):
                ok,corr,tot=_local_ok(r,prev,a,after); total+=1
                if not ok: good=False
                score_local[0]+=corr; score_local[1]+=tot
                try:
                    if simulate_bridge(r,prev,[a],horizon=1)[-1].cells==after.cells: whole+=1
                except Exception: pass
                prev=after
        if good: surv.append(r); score[r.describe()]={'local_cell_acc':round(score_local[0]/max(1,score_local[1]),3),'whole_board_transitions':whole,'total_transitions':total}
        else: elim.append(r)
    return surv,score
def predict_local_correct(rule,before,action,actual):
    return _local_ok(rule,before,action,actual)
