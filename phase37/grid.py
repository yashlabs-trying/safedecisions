"""Immutable rectangular grid observations and typed coordinates/actions."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Tuple, List, Optional
import hashlib, json, re
MASKED='<masked>'
UNKNOWN='<unknown>'
EMPTY='<empty>'
RUNNER_BACKGROUND='black'
@dataclass(frozen=True)
class GridObservation:
    height: int
    width: int
    cells: Tuple[Tuple[Any, ...], ...]
    @staticmethod
    def from_rows(rows) -> 'GridObservation':
        rows=[list(r) for r in rows]; h=len(rows); w=len(rows[0]) if h else 0
        if any(len(r)!=w for r in rows): raise ValueError('ragged_grid')
        return GridObservation(h,w,tuple(tuple(r) for r in rows))
    def cell(self,r,c):
        if not (0<=r<self.height and 0<=c<self.width): raise IndexError((r,c))
        return self.cells[r][c]
    def set_cell(self,r,c,value):
        rows=[list(row) for row in self.cells]; rows[r][c]=value; return GridObservation.from_rows(rows)
    def rows(self): return [list(r) for r in self.cells]
    def changed_cells(self,other:'GridObservation'):
        if (self.height,self.width)!=(other.height,other.width): raise ValueError('shape_mismatch')
        return tuple((r,c,self.cells[r][c],other.cells[r][c]) for r in range(self.height) for c in range(self.width) if self.cells[r][c]!=other.cells[r][c])
    def hash(self): return hashlib.sha256(json.dumps([[self.height,self.width],self.cells],sort_keys=True,default=str).encode()).hexdigest()
    def masked_positions(self): return tuple((r,c) for r in range(self.height) for c in range(self.width) if self.cells[r][c]==MASKED)
    @staticmethod
    def from_runner_rows(render, map_background=True):
        rows=[]
        for row in render:
            rr=[]
            for x in row:
                if isinstance(x,str):
                    lx=x.lower()
                    if lx in ('mask','masked'): rr.append(MASKED)
                    elif map_background and lx==RUNNER_BACKGROUND: rr.append(EMPTY)
                    else: rr.append(x)
                else: rr.append(x)
            rows.append(rr)
        return GridObservation.from_rows(rows)
    def to_runner_rows(self, background=RUNNER_BACKGROUND):
        return [[background if x==EMPTY else ('mask' if x==MASKED else x) for x in row] for row in self.cells]

@dataclass(frozen=True)
class GridAction:
    kind: str  # move_left/move_right/move_up/move_down/noop/click/reset/go_to_test/quit/submit/unknown
    row: Optional[int]=None
    col: Optional[int]=None
    text: str=''
    @staticmethod
    def move(name): return GridAction(kind='move_'+name,text=name)
    @staticmethod
    def click(row,col): return GridAction(kind='click',row=int(row),col=int(col),text=f'click({row},{col})')
    @staticmethod
    def noop(): return GridAction(kind='noop',text='noop')
    @staticmethod
    def protocol(name,text=''): return GridAction(kind=name,text=text or name)
    def validate(self, grid: GridObservation):
        if self.kind=='click':
            if self.row is None or self.col is None or not (0<=self.row<grid.height and 0<=self.col<grid.width): raise ValueError('click_out_of_bounds')
        return True
    def to_runner(self, grid: GridObservation) -> str:
        self.validate(grid)
        if self.kind.startswith('move_'): return self.kind[5:]
        if self.kind=='noop': return 'noop'
        if self.kind=='click': return f'click {self.col} {self.row}'  # runner click x y = col,row
        if self.kind=='go_to_test': return 'go-to-test'
        if self.kind in ('reset','quit'): return self.kind
        if self.kind=='submit': return self.text
        return self.text or 'noop'
    @staticmethod
    def from_runner(text:str, grid:Optional[GridObservation]=None):
        t=(text or '').strip()
        if t in ('left','right','up','down'): return GridAction.move(t)
        if t=='noop': return GridAction.noop()
        if t in ('go-to-test','reset','quit'): return GridAction.protocol(t.replace('-','_'),t)
        if t.startswith('choose_option_'): return GridAction.protocol('submit',t)
        if t.startswith('click'):
            parts=t.split(); x=int(parts[1]); y=int(parts[2])  # documented runner click x=col,y=row
            return GridAction.click(row=y,col=x)
        if t=='step': return GridAction.protocol('mfp_step','step')
        return GridAction(kind='unknown',text=t)
    @staticmethod
    def click_from_runner_range(text:str,row:int,col:int,grid:GridObservation):
        m=re.match(r'click \[(\d+)-(\d+)\] \[(\d+)-(\d+)\]',text)
        if not m: raise ValueError('not_click_range')
        x0,x1,y0,y1=map(int,m.groups())
        if not (x0<=col<=x1 and y0<=row<=y1): raise ValueError('click_out_of_declared_range')
        return GridAction.click(row,col)
