"""Minimal executable grid-rule learner: observation -> typed action -> changed cells -> candidates -> prediction."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, List, Tuple, Optional, Dict
from .grid import GridObservation, GridAction, EMPTY, MASKED, UNKNOWN
MAX_CANDIDATES=256
def _move_cell(r,c,dr,dc,h,w,boundary):
    nr,nc=r+dr,c+dc
    if boundary=='wrap':
        if 0<=nr<h and 0<=nc<w: return (nr,nc)
        return (nr%h,nc%w)
    if boundary=='clamp':
        return (min(h-1,max(0,nr)),min(w-1,max(0,nc)))
    # stay default
    if 0<=nr<h and 0<=nc<w: return (nr,nc)
    return (r,c)
@dataclass(frozen=True)
class MovementRule:
    delta: Tuple[int,int]; boundary: str='stay'
    def apply(self,grid:GridObservation,action:GridAction):
        if self.delta==(0,0): return grid
        rows=[[EMPTY for _ in range(grid.width)] for _ in range(grid.height)]
        for r in range(grid.height):
            for c in range(grid.width):
                v=grid.cells[r][c]
                if v in (EMPTY,MASKED,UNKNOWN): continue
                nr,nc=_move_cell(r,c,self.delta[0],self.delta[1],grid.height,grid.width,self.boundary)
                if rows[nr][nc] not in (EMPTY,): rows[r][c]=v  # collision: blocked mover stays
                else: rows[nr][nc]=v
        return GridObservation.from_rows(rows)
    def describe(self): return f'move{self.delta}/{self.boundary}'
@dataclass(frozen=True)
class ClickRule:
    # mode: constant (after=A for all), map_default (seen before->after else unchanged), identity, conditional_empty
    mode: str; color: Any=None; mapping: Tuple[Tuple[Any,Any],...]=()
    def apply(self,grid:GridObservation,action:GridAction):
        b=grid.cell(action.row,action.col)
        if self.mode=='identity': a=b
        elif self.mode=='constant': a=self.color
        elif self.mode=='map_default':
            d=dict(self.mapping); a=d.get(b,b)
        elif self.mode=='conditional_empty': a=self.color if b==EMPTY else b
        else: return None
        return grid.set_cell(action.row,action.col,a)
    def describe(self): return f'click/{self.mode}/{self.color}/{self.mapping}'
@dataclass
class RuleCandidate:
    name: str; move_rules: Dict[str,MovementRule]; click_rule: ClickRule; boundary_desc: str=''
    def predict(self,grid:GridObservation,action:GridAction):
        try:
            action.validate(grid)
            if action.kind.startswith('move_'):
                name=action.kind[5:]
                r=self.move_rules.get(name)
                return r.apply(grid,action) if r else None
            if action.kind=='noop': return grid
            if action.kind=='click': return self.click_rule.apply(grid,action)
            return None
        except Exception: return None
    def describe(self): return self.name
class GridLearner:
    def __init__(self):
        self.evidence=[]; self.resets=0; self.eliminations=[]; self.candidates=[]; self.initial_grid=None; self.action_counts={}
    def reset(self,grid:GridObservation):
        self.initial_grid=grid; self.resets+=1; self.evidence=[]; self.eliminations=[]; self.candidates=[]
    def observe(self,before:GridObservation,action:GridAction,after:GridObservation):
        if not action.kind.startswith('move_') and action.kind not in ('noop','click'): return
        self.evidence.append((before,action,after)); self.action_counts[action.kind]=self.action_counts.get(action.kind,0)+1
    def fit(self):
        move_names=['left','right','up','down']; per_action={}
        for name in move_names:
            trans=[(b,a,d) for b,a,d in self.evidence if a.kind=='move_'+name]
            deltas=set(); boundaries=set(); identity_fits=True
            for b,a,d in trans:
                ch=b.changed_cells(d)
                if not ch: continue
                identity_fits=False
                # infer delta from first moved non-empty cell; require all nonempty cells use same delta or blocked
                inferred=None
                for r in range(b.height):
                    for c in range(b.width):
                        v=b.cells[r][c]
                        if v in (EMPTY,MASKED,UNKNOWN): continue
                        if d.cells[r][c]!=v:  # moved from source empty
                            # find where this value went among changed after cells
                            for rr in range(d.height):
                                for cc in range(d.width):
                                    if d.cells[rr][cc]==v and b.cells[rr][cc]!=v:
                                        dv=(rr-r,cc-c); inferred=dv if inferred is None else inferred
                                        if dv!=inferred: break
                if inferred and inferred!=(0,0):
                    deltas.add(inferred)
                # detect blocked edge: before object adjacent edge, after same
                for r in range(b.height):
                    for c in range(b.width):
                        v=b.cells[r][c]
                        if v in (EMPTY,MASKED,UNKNOWN): continue
                        if d.cells[r][c]==v and not ch: boundaries.add('stay')
            if identity_fits and not trans: opts=[MovementRule((0,0),'stay')]
            elif identity_fits and trans: opts=[MovementRule((0,0),'stay')]
            elif len(deltas)==1:
                dv=next(iter(deltas)); opts=[MovementRule(dv,'stay'),MovementRule(dv,'wrap'),MovementRule(dv,'clamp'),MovementRule((0,0),'stay')]
            else: opts=[]
            per_action[name]=opts
        # click candidates from evidence
        ctrans=[(b,a,d) for b,a,d in self.evidence if a.kind=='click']
        mapping={}; after_colors=set(); before_colors=set(); only_clicked=True; nonempty_changed=False; identity_fits=True
        for b,a,d in ctrans:
            ch=b.changed_cells(d); bc=b.cell(a.row,a.col); ac=d.cell(a.row,a.col)
            if any((r,c)!=(a.row,a.col) for r,c,_,_ in ch): only_clicked=False
            if ch: identity_fits=False; nonempty_changed=True
            if bc!=ac:
                if bc in mapping and mapping[bc]!=ac: only_clicked=False
                mapping[bc]=ac; after_colors.add(ac); before_colors.add(bc)
        click_opts=[]
        if not ctrans:
            click_opts=[ClickRule('identity')]
        elif not only_clicked:
            click_opts=[]
        else:
            click_opts.append(ClickRule('identity'))
            click_opts.append(ClickRule('map_default',mapping=tuple(mapping.items())))
            if len(after_colors)==1:
                c=next(iter(after_colors)); click_opts.append(ClickRule('constant',color=c))
                if before_colors<= {EMPTY}: click_opts.append(ClickRule('conditional_empty',color=c))
        # product candidates bounded
        candidates=[]; bound_variants=set()
        for name in move_names:
            for o in per_action[name]: bound_variants.add((name,o))
        move_combos=[{}]
        for name in move_names:
            opts=per_action[name] or []
            new=[]
            for combo in move_combos:
                for o in opts:
                    if len(new)>=MAX_CANDIDATES: break
                    c=dict(combo); c[name]=o; new.append(c)
            move_combos=new[:MAX_CANDIDATES]
        for combo in move_combos:
            for cr in click_opts:
                nm=';'.join([f'{k}:{v.describe()}' for k,v in combo.items()]+[cr.describe()])
                candidates.append(RuleCandidate(nm,combo,cr))
                if len(candidates)>=MAX_CANDIDATES: break
            if len(candidates)>=MAX_CANDIDATES: break
        # filter on all evidence, logging witness eliminations
        survivors=[]; elim=[]
        for cand in candidates:
            bad=None
            for idx,(b,a,d) in enumerate(self.evidence):
                pred=cand.predict(b,a)
                if pred is None or pred.cells!=d.cells:
                    bad=(idx,a.text if hasattr(a,'text') else a.kind,b,a,d,pred); break
            if bad is None: survivors.append(cand)
            else:
                idx,atext,b,a,d,pred=bad
                elim.append({'candidate':cand.describe(),'witness_index':idx,'action':atext,'before_hash':b.hash(),'observed_hash':d.hash(),'predicted_hash':pred.hash() if pred else None})
        self.candidates=candidates; self.eliminations=elim; self.survivors=survivors
        return survivors
    def predict_mfp(self,initial:GridObservation,actions:List[GridAction],masked_final:GridObservation,choices:List[GridObservation]):
        """Simulate survivors from initial public grid through action history; validate unmasked final cells;
        compare predicted masked bounding box to choices. Return status/choice/evidence."""
        if not self.survivors: self.fit()
        alive=[]; eliminated=[]
        for cand in self.survivors:
            g=initial; ok=True
            for a in actions:
                g=cand.predict(g,a)
                if g is None: ok=False; break
            if not ok: eliminated.append({'candidate':cand.describe(),'reason':'action_unsupported'}); continue
            # check observed unmasked cells of final masked frame
            mismatch=None
            for r in range(initial.height):
                for c in range(initial.width):
                    obs=masked_final.cells[r][c]
                    if obs not in (MASKED,UNKNOWN) and g.cells[r][c]!=obs:
                        mismatch=(r,c,g.cells[r][c],obs); break
                if mismatch: break
            if mismatch: eliminated.append({'candidate':cand.describe(),'reason':'unmasked_mismatch','witness':mismatch,'predicted_grid_hash':g.hash()}); continue
            alive.append((cand,g))
        if not alive:
            return {'status':'UNKNOWN','reason':'no_candidate_fits_unmasked_final','competing_explanations':[c.describe() for c in self.survivors[:8]],'eliminated':eliminated,'predicted_choices':[]}
        mask_pos=masked_final.masked_positions()
        if not mask_pos:
            return {'status':'UNKNOWN','reason':'no_masked_cells','competing_explanations':[],'eliminated':eliminated,'predicted_choices':[]}
        rmin=min(r for r,c in mask_pos); rmax=max(r for r,c in mask_pos); cmin=min(c for r,c in mask_pos); cmax=max(c for r,c in mask_pos)
        pred_choice_hits=[]; competing=[]
        for cand,g in alive:
            # map predicted masked cells to offered choice grids (assuming rectangle mask aligned with choice dimensions)
            match_indices=[]
            for idx,ch in enumerate(choices):
                if ch.height==rmax-rmin+1 and ch.width==cmax-cmin+1:
                    ok=True
                    for r in range(rmin,rmax+1):
                        for c in range(cmin,cmax+1):
                            if masked_final.cells[r][c]==MASKED and ch.cells[r-rmin][c-cmin]!=g.cells[r][c]: ok=False; break
                        if not ok: break
                    if ok: match_indices.append(idx)
                else:
                    # fallback flattened row-major masked sequence equality
                    pred_cells=tuple(g.cells[r][c] for r in range(rmin,rmax+1) for c in range(cmin,cmax+1))
                    ch_cells=tuple(ch.cells[r][c] for r in range(ch.height) for c in range(ch.width))
                    if pred_cells==ch_cells: match_indices.append(idx)
            competing.append({'candidate':cand.describe(),'matching_choices':match_indices,'predicted_hash':g.hash()})
            if len(match_indices)==1: pred_choice_hits.append(match_indices[0])
        unique=set(pred_choice_hits)
        if len(unique)==1 and competing and all(len(x['matching_choices'])==1 for x in competing):
            return {'status':'SELECTED','choice':next(iter(unique)),'competing_explanations':competing,'eliminated':eliminated}
        # multiple survivors/choices or none -> UNKNOWN
        return {'status':'UNKNOWN','reason':'multiple_candidates_or_choices' if competing else 'no_matching_choice','competing_explanations':competing,'eliminated':eliminated,'predicted_choices':sorted(unique)}
