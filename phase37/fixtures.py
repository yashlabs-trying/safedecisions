from __future__ import annotations
import json, hashlib, sqlite3
from pathlib import Path
from .grid import GridObservation, GridAction, MASKED, UNKNOWN, EMPTY
from .learner import GridLearner, MovementRule, ClickRule
def _grid(rows): return GridObservation.from_rows(rows)
def board_fixture():
    rows=[['r0c0','r0c1','r0c2','r0c3'],['r1c0','r1c1','r1c2','r1c3'],['r2c0','r2c1','r2c2','r2c3']]
    g=_grid(rows); rt=GridObservation.from_runner_rows(g.to_runner_rows()); ok=rt==g and g.height==3 and g.width==4 and all(g.cell(r,c)==rows[r][c] for r in range(3) for c in range(4))
    changed=g.set_cell(0,3,'changed'); diff=g.changed_cells(changed); ok2=(diff==((0,3,'r0c3','changed'),) and g.cell(0,3)=='r0c3')
    # runner click coordinate conversion: click x y operates on [y][x]; row!=col
    action=GridAction.click(row=1,col=3); runner_text=action.to_runner(g); parsed=GridAction.from_runner(runner_text)
    # synthetic runner board applying click as grid[y][x]
    runner_grid=[list(r) for r in g.to_runner_rows()]; x,y=map(int,runner_text.split()[1:3]); runner_grid[y][x]='clicked'; dec=GridObservation.from_runner_rows(runner_grid); diff2=g.changed_cells(dec)
    ok3=(runner_text=='click 3 1' and parsed.row==1 and parsed.col==3 and diff2==((1,3,'r1c3','clicked'),))
    return {'cases':3,'passed':int(ok)+int(ok2)+int(ok3),'details':{'roundtrip_asymmetric':ok,'corner_change_changed_cells':ok2,'runner_click_row1_col3_maps_to_row1_col3':ok3,'runner_text':runner_text,'diff':diff2}}
def movement_fixture():
    H,W=5,4; bg=lambda: [[EMPTY for _ in range(W)] for _ in range(H)]
    def obj(r,c):
        rows=bg(); rows[r][c]='red'; return _grid(rows)
    evidence=[]
    # interior moves establish deltas
    start=(2,2)
    for act,(dr,dc) in [('left',(0,-1)),('right',(0,1)),('up',(-1,0)),('down',(1,0))]:
        b=obj(*start); a=GridAction.move(act); after=obj(start[0]+dr,start[1]+dc); evidence.append((b,a,after))
    # boundary blocking establishes stay for each direction
    for act,(r,c) in [('left',(2,0)),('right',(2,W-1)),('up',(0,2)),('down',(H-1,2))]:
        b=obj(r,c); evidence.append((b,GridAction.move(act),obj(r,c)))
    l=GridLearner(); l.observe(*evidence[0]);
    for e in evidence[1:]: l.observe(*e)
    surv=l.fit()
    # fresh positions incl boundaries
    fresh=[((0,0),['left','up']),((H-1,W-1),['right','down']),((1,1),['right','down','left']),((3,2),['up','right'])]
    passed=0; details=[]
    for pos,acts in fresh:
        g=obj(*pos); pred_ok=True; cur=(pos[0],pos[1])
        for act in acts:
            dr,dc={'left':(0,-1),'right':(0,1),'up':(-1,0),'down':(1,0)}[act]
            r,c=cur; nr,nc=r+dr,c+dc; cur=(nr,nc) if 0<=nr<H and 0<=nc<W else cur
            preds=set()
            for cand in surv:
                pg=cand.predict(g,GridAction.move(act))
                if pg is not None: preds.add(pg.cells)
            exp=obj(*cur).cells
            if preds!={exp}: pred_ok=False; break
            g=obj(*cur)
        passed+=int(pred_ok); details.append({'start':pos,'actions':acts,'pass':pred_ok})
    return {'cases':len(fresh),'passed':passed,'survivors':len(surv),'eliminations':len(l.eliminations),'details':details}
def click_fixture():
    H,W=5,4; base=lambda: [[EMPTY for _ in range(W)] for _ in range(H)]
    def board(r,c,before):
        rows=base(); rows[r][c]=before; return _grid(rows)
    l=GridLearner(); clicks=[((1,1),EMPTY),((3,2),'blue'),((0,0),'green')]
    for (r,c),before in clicks:
        b=board(r,c,before); a=GridAction.click(r,c); rows=base(); rows[r][c]='red'; after=_grid(rows); l.observe(b,a,after)
    surv=l.fit()
    fresh=[((0,3),EMPTY),((4,1),EMPTY),((2,0),'blue')]  # unseen coords with previously observed before colors
    passed=0; details=[]
    for (r,c),before in fresh:
        b=board(r,c,before); preds=set()
        for cand in surv:
            pg=cand.predict(b,GridAction.click(r,c))
            if pg is not None: preds.add(pg.cells)
        rows=base(); rows[r][c]='red'; ok=(preds=={_grid(rows).cells})
        passed+=int(ok); details.append({'click':[r,c],'before':before,'pass':ok,'n_distinct_predictions':len(preds)})
    return {'cases':len(fresh),'passed':passed,'survivors':len(surv),'eliminations':len(l.eliminations),'details':details}
def _train_movement_learner():
    H,W=5,4; bg=lambda: [[EMPTY for _ in range(W)] for _ in range(H)]
    def obj(r,c):
        rows=bg(); rows[r][c]='red'; return _grid(rows)
    l=GridLearner()
    for act,(dr,dc) in [('left',(0,-1)),('right',(0,1)),('up',(-1,0)),('down',(1,0))]:
        for r,c in [(2,2),(r2:=1,1)]:
            b=obj(r,c); after=obj(max(0,min(H-1,r+dr)),max(0,min(W-1,c+dc)))
            l.observe(b,GridAction.move(act),after)
    for act,(r,c) in [('left',(2,0)),('right',(2,W-1)),('up',(0,2)),('down',(H-1,2))]:
        l.observe(obj(r,c),GridAction.move(act),obj(r,c))
    l.fit(); return l,H,W,obj
def masked_fixture():
    l,H,W,obj=_train_movement_learner()
    initial=obj(1,1); actions=[GridAction.move('right'),GridAction.move('right'),GridAction.move('down')]
    final=obj(2,3)  # last visible at t=2 would be (1,3)
    last_visible=obj(1,3)
    # mask a 2x2 region rows1-2 cols2-3 of final; choices are 2x2 patches
    def patch(r0,c0):
        f=final; rows=[[f.cell(r,c) for c in range(c0,c0+2)] for r in range(r0,r0+2)]; return _grid(rows)
    # final masked frame: cells in rows1-2 cols2-3 masked
    mrows=final.rows(); mrows[1][2]=MASKED; mrows[1][3]=MASKED; mrows[2][2]=MASKED; mrows[2][3]=MASKED
    masked=_grid(mrows)
    actual_patch=[[final.cell(r,c) for c in range(2,4)] for r in range(1,3)]
    wrong_last=[[last_visible.cell(r,c) for c in range(2,4)] for r in range(1,3)]
    choices=[_grid(wrong_last),_grid(actual_patch),_grid([[EMPTY,EMPTY],[EMPTY,EMPTY]]),_grid([['red',EMPTY],[EMPTY,EMPTY]]),_grid([[EMPTY,'red'],[EMPTY,EMPTY]]),_grid([['blue','red'],[EMPTY,EMPTY]])]
    res=l.predict_mfp(initial,actions,masked,choices)
    # wrong-copy baseline: copying last visible patch selects choice0 not actual
    copy_idx=next(i for i,ch in enumerate(choices) if ch.rows()==wrong_last)
    ok=(res['status']=='SELECTED' and res['choice']==1 and copy_idx==0)
    return {'cases':1,'passed':int(ok),'result':res,'last_visible_copy_would_choose':copy_idx,'correct_choice':1}
def ambiguous_fixture():
    H,W=4,4; base=lambda: [[EMPTY for _ in range(W)] for _ in range(H)]
    l=GridLearner()
    b=_grid(base()); a=GridAction.click(1,1); rows=base(); rows[1][1]='red'; after=_grid(rows); l.observe(b,a,after); l.fit()
    # fresh trajectory: start has blue at (2,2); click positions differ from row/col; predicted region is 1x1 masked at (2,2)
    init_rows=base(); init_rows[2][2]='blue'; init=_grid(init_rows)
    actions=[GridAction.click(2,2)]
    # masked final: all grid same as init except cell(2,2) MASKED; choices red vs blue 1x1
    mrows=init.rows(); mrows[2][2]=MASKED; masked=_grid(mrows)
    choices=[_grid([['red']]), _grid([['blue']])]
    res=l.predict_mfp(init,actions,masked,choices)
    ok=(res['status']=='UNKNOWN' and len(res.get('competing_explanations',[]))>=2)
    return {'cases':1,'passed':int(ok),'result':res}
def scalar_regression_fixture():
    # frozen Phase36 scalar sample: compare pinned hashes of stored fixed840 A/P34 rows and run existing scalar unit tests separately
    db=Path('/Users/harshvardhansinghshekhawat/phase34-fixed840-verifier/reports/phase34-fixed840-qualification/raw/fixed840.sqlite3')
    ids=['96c08e34a6b5de4350fe','1f129aadad484d9f17bd','5fac66221a01f9ac2d80']
    if not db.exists(): return {'cases':0,'passed':0,'error':'frozen_db_missing'}
    con=sqlite3.connect(db); rows={}
    for wid in ids:
        r=json.loads(con.execute("select payload from results where world_id=? and arm='P34'",(wid,)).fetchone()[0]); rows[wid]={'trace_hash':r['trace_hash'],'pool_hash':r['pool_hash'],'selected_descriptor':r['selected_descriptor'],'metrics80':r['metrics']['80']}
    con.close()
    # current frozen scalar replay via phase36 code on identical world/action history
    from phase28.bench import worlds
    from phase32.discovery import run_baseline_active
    from phase34.elimination import run_selector
    wm={w['id']:w for s in ('fresh','repeat') for w in worlds.suites()[s]}
    passed=0; details=[]
    for wid in ids:
        w=wm[wid]; env,res,_=run_baseline_active(w); rr=run_selector(w,'repeated',baseline=(env,res,0))
        ok=(rr['stats']['trace_hash']==rows[wid]['trace_hash'] and rr['stats']['pool_hash']==rows[wid]['pool_hash'] and json.loads(json.dumps(rr['selected'][2] if rr['selected'] else None))==rows[wid]['selected_descriptor'])
        passed+=int(ok); details.append({'world_id':wid,'match':ok,'trace_hash':rr['stats']['trace_hash']})
    return {'cases':len(ids),'passed':passed,'details':details,'sample_hashes':rows}
def run_all():
    out={'board':board_fixture(),'movement':movement_fixture(),'click':click_fixture(),'masked':masked_fixture(),'ambiguous':ambiguous_fixture(),'scalar_regression':scalar_regression_fixture()}
    out['totals']={'cases':sum(v['cases'] for v in out.values()),'passed':sum(v['passed'] for v in out.values())}
    return out
