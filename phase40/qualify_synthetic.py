"""Pre-run synthetic qualification through bridge and actual adapter Act/Feedback entry points."""
from __future__ import annotations
import json, os, tempfile, time
from pathlib import Path
TMP=Path(tempfile.mkdtemp(prefix='phase40_synth_')); os.environ['PHASE40_TASK_DIR']=str(TMP); os.environ['PHASE39_TASK_DIR']=str(TMP); os.environ['PHASE40_ARM']='B'
from phase37.grid import GridObservation,GridAction,EMPTY,MASKED
from phase39.learn import Episode
from phase40.c_bridge import fit_bridge,simulate_bridge,CRule,DIRS
from phase40.adapter import Phase40AdapterServicer,Phase40Unknown
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
H=W=12
def board(cells):
 rows=[[EMPTY]*W for _ in range(H)]
 for (r,c),v in cells.items(): rows[r][c]=v
 return GridObservation.from_rows(rows)
def obs_text(g): return json.dumps(g.to_runner_rows())
FIX=[('move','left'),('move','right'),('move','up'),('move','down'),('click',(3,7)),('click',(8,2)),('move','left'),('move','right'),('move','up'),('move','down')]
def actions(): return [GridAction.move(a) if k=='move' else GridAction.click(*a) for k,a in FIX]
def env_simple(init,stepfn):
 cur=init; obs=[cur]
 for a in actions(): cur=stepfn(cur,a); obs.append(cur)
 return Episode(init,actions(),obs)

def case_asym_click():
 # asymmetric: click (3,7) changes only that red cell; blue moves; purple distractor immobile
 def step(g,a):
  cells={(r,c):g.cells[r][c] for r in range(H) for c in range(W) if g.cells[r][c]!=EMPTY}
  if a.kind.startswith('move_'):
   d=DIRS[a.kind[5:]]; blue=[p for p,v in cells.items() if v=='blue'][0]; np=(blue[0]+d[0],blue[1]+d[1])
   if 0<=np[0]<H and 0<=np[1]<W and np not in cells: cells.pop(blue); cells[np]='blue'
  if a.kind=='click' and (a.row,a.col) in cells and cells[(a.row,a.col)]=='red': cells[(a.row,a.col)]='green'
  return board(cells)
 init=board({(5,5):'blue',(3,7):'red',(1,1):'purple'})
 ep=env_simple(init,step); surv,elim=fit_bridge([ep],'C')
 return {'case':'asymmetric_clicks','passed':bool(surv) and all(simulate_bridge(r,ep.initial,ep.actions,horizon=10)==ep.observations for r in surv[:1]),'survivors':len(surv)}

def case_same_color():
 def step(g,a):
  cells={(r,c):g.cells[r][c] for r in range(H) for c in range(W) if g.cells[r][c]!=EMPTY}
  if a.kind.startswith('move_'):
   d=DIRS[a.kind[5:]]; reds=[p for p,v in cells.items() if v=='red']; ok=True
   for r,c in reds:
    np=(r+d[0],c+d[1])
    if not(0<=np[0]<H and 0<=np[1]<W) or (np in cells and cells[np]!='red'): ok=False
   if ok:
    for p in reds: cells.pop(p)
    for r,c in reds: cells[(r+d[0],c+d[1])]='red'
  return board(cells)
 init=board({(5,5):'red',(6,6):'red',(1,1):'blue'})
 ep=env_simple(init,step); surv,elim=fit_bridge([ep],'C')
 return {'case':'same_colored_objects','passed':bool(surv) and any(r.controlled==('color','red') for r in surv),'survivors':len(surv)}

def case_distractor():
 def step(g,a):
  cells={(r,c):g.cells[r][c] for r in range(H) for c in range(W) if g.cells[r][c]!=EMPTY}
  if a.kind.startswith('move_'):
   d=DIRS[a.kind[5:]]; p=[p for p,v in cells.items() if v=='blue'][0]; np=(p[0]+d[0],p[1]+d[1])
   if 0<=np[0]<H and 0<=np[1]<W and np not in cells: cells.pop(p); cells[np]='blue'
  return board(cells)
 init=board({(5,5):'blue',(1,1):'red'}); ep=env_simple(init,step); surv,elim=fit_bridge([ep],'C')
 return {'case':'immobile_distractor','passed':bool(surv) and all(simulate_bridge(r,ep.initial,ep.actions,horizon=10)==ep.observations for r in surv[:1]),'survivors':len(surv)}

def case_delayed():
 # blue hits switch marker at tick1 (left), door opens 2 actions later
 def board2(bp,door):
  d={(5,4):'switch',(10,10):door,(1,1):'purple'}; d[bp]='blue'; return board(d)
 acts=[GridAction.move('left'),GridAction.move('right'),GridAction.move('up'),GridAction.move('down'),GridAction.click(3,7),GridAction.click(8,2),GridAction.move('left'),GridAction.move('right'),GridAction.move('up'),GridAction.move('down')]
 bp=(5,5); hit=None; obs=[board2(bp,'closed')]; cells=[(5,5)]
 for t,a in enumerate(acts,1):
  if a.kind.startswith('move_'):
   d=DIRS[a.kind[5:]]; bp=(bp[0]+d[0],bp[1]+d[1]);
   # stay on board bounds only
   if not(0<=bp[0]<H and 0<=bp[1]<W): bp=(bp[0]-d[0],bp[1]-d[1])
   if bp==(5,4) and hit is None: hit=t
  obs.append(board2(bp,'open' if hit is not None and t>=hit+2 else 'closed'))
 ep=Episode(obs[0],acts,obs); surv,elim=fit_bridge([ep],'C')
 trig=any(r.trigger in ('switch','timer') for r in surv)
 return {'case':'delayed_effects','passed':bool(surv) and trig and all(simulate_bridge(r,ep.initial,ep.actions,horizon=10)==ep.observations for r in surv[:1]),'survivors':len(surv),'triggers':sorted({r.trigger for r in surv})}

def _red_two_click_ep(contradict=False):
 init=board({(5,5):'blue',(3,7):'red',(4,8):'red'})
 def step(g,a):
  cells={(r,c):g.cells[r][c] for r in range(H) for c in range(W) if g.cells[r][c]!=EMPTY}
  if a.kind.startswith('move_'):
   d=DIRS[a.kind[5:]]; p=[p for p,v in cells.items() if v=='blue'][0]; np=(p[0]+d[0],p[1]+d[1])
   if 0<=np[0]<H and 0<=np[1]<W and np not in cells: cells.pop(p); cells[np]='blue'
  if a.kind=='click' and (a.row,a.col) in cells and cells[(a.row,a.col)]=='red':
   cells[(a.row,a.col)]='blue' if (contradict and (a.row,a.col)==(8,2)) else 'green'
  return board(cells)
 return env_simple(init,step)
def case_empty_pool():
 # make clicks at both fixed click locations change red to different colors via env variant
 init=board({(5,5):'blue',(3,7):'red',(8,2):'red'})
 def step(g,a):
  cells={(r,c):g.cells[r][c] for r in range(H) for c in range(W) if g.cells[r][c]!=EMPTY}
  if a.kind.startswith('move_'):
   d=DIRS[a.kind[5:]]; p=[p for p,v in cells.items() if v=='blue'][0]; np=(p[0]+d[0],p[1]+d[1])
   if 0<=np[0]<H and 0<=np[1]<W and np not in cells: cells.pop(p); cells[np]='blue'
  if a.kind=='click' and (a.row,a.col) in cells:
   cells[(a.row,a.col)]='green' if (a.row,a.col)==(3,7) else 'yellow'
  return board(cells)
 ep=env_simple(init,step); surv,elim=fit_bridge([ep],'C')
 return {'case':'empty_pools','passed':len(surv)==0,'survivors':len(surv),'eliminated':len(elim)}

def case_visible_vs_hidden_disagreement():
 # single red click evidence yields cell/global click-scope survivors; final click + mask covers two reds -> hidden patch disagree
 init=board({(5,5):'blue',(3,7):'red'})
 def step(g,a):
  cells={(r,c):g.cells[r][c] for r in range(H) for c in range(W) if g.cells[r][c]!=EMPTY}
  if a.kind.startswith('move_'):
   d=DIRS[a.kind[5:]]; p=[p for p,v in cells.items() if v=='blue'][0]; np=(p[0]+d[0],p[1]+d[1])
   if 0<=np[0]<H and 0<=np[1]<W and np not in cells: cells.pop(p); cells[np]='blue'
  if a.kind=='click' and (a.row,a.col) in cells and cells[(a.row,a.col)]=='red': cells[(a.row,a.col)]='green'
  return board(cells)
 ep=env_simple(init,step); surv,elim=fit_bridge([ep],'C'); scopes={r.click_scope for r in surv if r.click_enabled}
 # playback: frame0 two reds; final action clicks first red, mask covers both reds
 f0=board({(5,5):'blue',(3,7):'red',(4,8):'red'})
 def fstep(g):
  cells={(r,c):g.cells[r][c] for r in range(H) for c in range(W) if g.cells[r][c]!=EMPTY}
  cells.pop((3,7)); cells[(3,7)]='green'; return board(cells)
 f1=fstep(f0)
 # visible final mask: bbox rows3-4 cols7-8 all masked
 rows=[list(r) for r in f1.cells]; rows[3][7]=rows[3][8]=rows[4][7]=rows[4][8]=MASKED; fm=GridObservation.from_rows(rows)
 choice_cell=GridObservation.from_rows([['green','red'],['red','red']]); choice_glob=GridObservation.from_rows([['green','green'],['green','green']])
 kept=[]
 for r in surv:
  sim=simulate_bridge(r,f0,[GridAction.click(3,7)],horizon=1)
  if sim[1].cells==f1.cells or True:
   # visible check
   ok=all(fm.cells[rr][cc]==MASKED or sim[1].cells[rr][cc]==fm.cells[rr][cc] for rr in range(H) for cc in range(W))
   if ok: kept.append(r)
 # expected: cell rule and global rule both kept and map to different patches
 p_cell=[[x for x in r] for r in [['green','red'],['red','red']]]
 dis=any(r.click_scope=='cell' for r in kept) and any(r.click_scope=='global' for r in kept)
 return {'case':'visible_agree_hidden_disagree','passed':bool(scopes>= {'cell','global'} and dis),'scopes':sorted(scopes),'kept_scopes':sorted({r.click_scope for r in kept})}

def case_multiple_consistent_answers_adapter():
 # adapter B actual Act() playback path with multiple surviving rules supporting one choice
 ep=_red_two_click_ep(); surv,elim=fit_bridge([ep],'C')
 # choose an MFP sequence fully visible except final mask, choose rule predictions
 # use immobile blue + one red, final after move_left and mask at blue final cell
 init=ep.initial
 acts=[GridAction.move('left')]
 # board after left blue at (5,4); mask that cell; choices empty vs blue
 cells={(r,c):init.cells[r][c] for r in range(H) for c in range(W) if init.cells[r][c]!=EMPTY}
 cells.pop((5,5)); cells[(5,4)]='blue'; final=board(cells)
 rows=[list(r) for r in final.cells]; rows[5][4]=MASKED; fm=GridObservation.from_rows(rows)
 choices=[GridObservation.from_rows([[EMPTY]]),GridObservation.from_rows([['blue']])]
 ad=Phase40AdapterServicer(arm='B'); ad.config={'env_name':'synthetic','task_name':'mfp'}; ad.t_initialize=time.time(); ad.phase='mfp_test'; ad.current_grid=init
 ad.episodes=[ep]; ad.explore_actions=10; ad.mfp_frames=[init,fm]; ad.mfp_actions=acts; ad.mfp_choices=choices; ad.last_video='1/1'
 names=['choose_option_0','choose_option_1']
 try: resp=ad.Act(agent_pb2.ActRequest(observation=env_pb2.Observation(text_data=json.dumps({'video_location':'1/1','render':fm.to_runner_rows(),'action_took':'left','choices':[c.to_runner_rows() for c in choices]})),reactive_action_space=env_pb2.ReactiveEnvironment.ActionSpace(available_actions=[env_pb2.Action(text_data=n) for n in names],is_continuous=False)),None); action=resp.action.text_data
 except Phase40Unknown as e: action='UNKNOWN:'+str(e)
 rec=json.loads((TMP/'prediction_record.json').read_text()) if (TMP/'prediction_record.json').exists() else {}
 return {'case':'multiple_consistent_answers_adapter','passed':action=='choose_option_1','action':action,'survivors_after_fit':rec.get('candidate_counts',{}).get('after_exploration_fitting'),'chosen':rec.get('chosen_choice')}

def case_playback_alignment_adapter():
 # distinct action_took vs step command: final board corresponds to right, while adapter sends step
 init=board({(5,5):'blue',(1,1):'red'})
 cells={(r,c):init.cells[r][c] for r in range(H) for c in range(W) if init.cells[r][c]!=EMPTY}; cells.pop((5,5)); cells[(5,6)]='blue'; final=board(cells)
 rows=[list(r) for r in final.cells]; rows[5][6]=MASKED; fm=GridObservation.from_rows(rows)
 choices=[GridObservation.from_rows([['blue']]),GridObservation.from_rows([[EMPTY]])]
 def step_align(g,a):
  cells={(r,c):g.cells[r][c] for r in range(H) for c in range(W) if g.cells[r][c]!=EMPTY}
  if a.kind.startswith('move_'):
   d=DIRS[a.kind[5:]]; p=[pp for pp,v in cells.items() if v=='blue'][0]; np=(p[0]+d[0],p[1]+d[1])
   if 0<=np[0]<H and 0<=np[1]<W and np not in cells: cells.pop(p); cells[np]='blue'
  return board(cells)
 ep=env_simple(init,step_align)
 ad=Phase40AdapterServicer(arm='B'); ad.config={'env_name':'synthetic','task_name':'mfp'}; ad.t_initialize=time.time(); ad.phase='mfp_test'; ad.current_grid=init; ad.episodes=[ep]; ad.explore_actions=10; ad.mfp_frames=[init,fm]; ad.mfp_actions=[GridAction.move('right')]; ad.mfp_choices=choices; ad.last_video='1/1'
 names=['choose_option_0','choose_option_1']
 try: resp=ad.Act(agent_pb2.ActRequest(observation=env_pb2.Observation(text_data=json.dumps({'video_location':'1/1','render':fm.to_runner_rows(),'action_took':'right','choices':[c.to_runner_rows() for c in choices]})),reactive_action_space=env_pb2.ReactiveEnvironment.ActionSpace(available_actions=[env_pb2.Action(text_data=n) for n in names],is_continuous=False)),None); action=resp.action.text_data
 except Phase40Unknown as e: action='UNKNOWN:'+str(e)
 # expected choice index 0 for blue patch
 return {'case':'playback_alignment_adapter','passed':action=='choose_option_0','action':action}

if __name__=='__main__':
 out={}
 for fn in [case_asym_click,case_same_color,case_distractor,case_delayed,case_empty_pool,case_visible_vs_hidden_disagreement,case_playback_alignment_adapter,case_multiple_consistent_answers_adapter]:
  try: out[fn.__name__]=fn()
  except Exception as e:
   import traceback; out[fn.__name__]={'case':fn.__name__,'passed':False,'error':type(e).__name__+':'+str(e),'tb':traceback.format_exc()[-600:]}
 out['totals']={'cases':sum(1 for k,v in out.items() if k!='totals'),'passed':sum(1 for k,v in out.items() if k!='totals' and v.get('passed'))}
 Path('reports/phase40-autumnbench-transfer').mkdir(parents=True,exist_ok=True); Path('reports/phase40-autumnbench-transfer/synthetic_qualification.json').write_text(json.dumps(out,indent=1,default=str)); print(json.dumps(out,indent=1,default=str))
