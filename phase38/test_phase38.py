import unittest
from phase37.grid import GridObservation,GridAction,EMPTY
from phase38.audit import SelectiveColorRule,fit_selective
class T(unittest.TestCase):
    def test_selective_color_rule_generalizes_new_coords_and_colors(self):
        H,W=6,6
        def board(gpos,ppos):
            rows=[[EMPTY for _ in range(W)] for _ in range(H)]
            for r,c in gpos: rows[r][c]='green'
            for r,c in ppos: rows[r][c]='purple'
            return GridObservation.from_rows(rows)
        ppos=((4,5),); start=((2,2),(3,2)); ev=[]
        for act,(dr,dc) in [('left',(0,-1)),('right',(0,1)),('up',(-1,0)),('down',(1,0))]:
            g1=tuple((r+dr,c+dc) for r,c in start); ev.append((board(start,ppos),GridAction.move(act),board(g1,ppos)))
        for act,pos in [('left',((2,0),(3,0))),('right',((2,5),(3,5))),('up',((0,2),(1,2))),('down',((4,2),(5,2)))]:
            ev.append((board(pos,ppos),GridAction.move(act),board(pos,ppos)))
        rules=fit_selective(ev); self.assertEqual(len(rules),1); rule=rules[0]
        for pos,acts in [(((2,1),(3,1)),['left','up']),(((4,2),(5,2)),['down','right']),(((0,3),(1,3)),['up','left'])]:
            cur=pos
            for act in acts:
                dr,dc={'left':(0,-1),'right':(0,1),'up':(-1,0),'down':(1,0)}[act]
                targets=tuple((r+dr,c+dc) for r,c in cur)
                exp=cur if any(not (0<=r<H and 0<=c<W) for r,c in targets) else targets
                pred=rule.apply(board(cur,ppos),GridAction.move(act)); self.assertEqual(pred.cells,board(exp,ppos).cells)
                cur=exp
if __name__=='__main__': unittest.main()
