"""Generic visible-contact overlap predictor: controlled color enters occupied target color; target renders above, mover hidden."""
from __future__ import annotations
import copy
from phase37.grid import GridObservation,EMPTY,MASKED
from phase40.c_bridge import CRule,simulate_bridge,DIRS

def predict_step(rule,grid,action):
    if getattr(rule,'contact_overlap',False) and action.kind.startswith('move_') and rule.controlled[0]=='color':
        ctrl=rule.controlled[1]; target=getattr(rule,'contact_target_color',None)
        base=simulate_bridge(rule,grid,[action],horizon=1)[-1]
        if target:
            dr,dc=DIRS[action.kind[5:]]
            ctrl_cells=[(r,c) for r in range(grid.height) for c in range(grid.width) if grid.cells[r][c]==ctrl]
            blocked=False; contact=False
            for r,c in ctrl_cells:
                nr,nc=r+dr,c+dc
                if not(0<=nr<grid.height and 0<=nc<grid.width): blocked=True; break
                v=grid.cells[nr][nc]
                if v==target: contact=True
                elif v not in (EMPTY,MASKED): blocked=True; break
            if contact and not blocked and base.cells==grid.cells:
                rows=[list(r) for r in grid.cells]
                for r,c in ctrl_cells: rows[r][c]=EMPTY
                return GridObservation.from_rows(rows)
        return base
    return simulate_bridge(rule,grid,[action],horizon=1)[-1]

def contact_variants(rules,grid):
    colors=sorted({grid.cells[r][c] for r in range(grid.height) for c in range(grid.width) if grid.cells[r][c] not in (EMPTY,MASKED,'wall','switch')})
    out=[]
    for r in rules:
        out.append(r)
        if r.controlled[0]=='color':
            for t in colors:
                if t==r.controlled[1]: continue
                nr=copy.copy(r); nr.contact_overlap=True; nr.contact_target_color=t; out.append(nr)
    return out
