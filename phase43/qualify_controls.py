"""Local known-rule controls through Phase43 adapter parser/dispatcher/completion."""
from __future__ import annotations
import copy,json,os,sys,tempfile
from pathlib import Path
os.environ.setdefault('PHASE43_TASK_DIR',tempfile.mkdtemp(prefix='phase43_ctl_'))
from phase37.grid import GridObservation,GridAction,EMPTY
from phase39.learn import Episode
from phase40.c_bridge import CRule,DIRS,fit_bridge,simulate_bridge
from phase43.adapter import Phase43AdapterServicer
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
H=W=6
def board(cells):
 rows=[[EMPTY]*W for _ in range(H)]
 for (r,c),v in cells.items(): rows[r][c]=v
 return GridObservation.from_rows(rows)
def plan_obs(cur,goal,mask):
 return json.dumps({'render':cur.to_runner_rows(),'goal':goal.to_runner_rows(),'highlight_mask':mask})
def mask_at(cells):
 return [[1 if (r,c) in cells else 0 for c in range(W)] for r in range(H)]
NAMES=['left','right','up','down','click [0-5] [0-5]','noop','quit']
def goal_ok(cur,goal,mask):
 return all((not mask[r][c]) or cur.cells[r][c]==goal.cells[r][c] for r in range(H) for c in range(W))
class Script:
 def __init__(self,seq): self.script=seq
class ClickSelect:
 def __init__(self): self.script=[GridAction.click(2,2),GridAction.move('left'),GridAction.move('left')]
 def step(self,cur,a,selected=None):
  cells={(r,c):cur.cells[r][c] for r in range(H) for c in range(W) if cur.cells[r][c]!=EMPTY}
  if a.kind=='click':
   sel=(a.row,a.col) if (a.row,a.col) in cells else selected
   return cur,sel
  if a.kind.startswith('move_'):
   dr,dc=DIRS[a.kind[5:]]; sel=selected or (4,4)
   if sel in cells:
    np=(sel[0]+dr,sel[1]+dc)
    if 0<=np[0]<H and 0<=np[1]<W and np not in cells:
     col=cells.pop(sel); cells[np]=col; sel=np
   return board(cells),sel
  return cur,selected

def run_fixture(name,cur,goal,mask,true_rule=None,custom=None,script_seq=None,modes=('scripted','frozen_known','revision_known','learned')):
 out={}
 for mode in modes:
  c=copy.deepcopy(cur); sel=None; ok=False; trace=[]; ad=Phase43AdapterServicer(); ad.config={'task_name':'planning','env_name':'local'}; ad.task_name='planning'
  if mode=='scripted':
   ad.mode='scripted'; ad.forced_rules=Script(script_seq)
  elif mode=='frozen_known': ad.mode='frozen'; ad.forced_rules=[true_rule]
  elif mode=='revision_known': ad.mode='revision'; ad.forced_rules=[true_rule]
  else:
   # learned from identical fixed exploration evidence using true rule
   acts=[GridAction.move(d) for d in ('left','right','up','down')]+[GridAction.noop()]*6
   if custom:
    ev=[]; g=cur
    for a in acts: ng,sel=custom.step(g,a,sel); ev.append((g,a,ng)); g=ng
    ad.episodes=[Episode(cur,[e[1] for e in ev],[cur]+[e[2] for e in ev])]
   else:
    sim=simulate_bridge(true_rule,cur,acts,horizon=10); ad.episodes=[Episode(cur,acts,sim)]
   ad.forced_rules=None; ad.mode='revision'
  ad.phase='planning_test'; ad.plan_goal=None; ad.plan_cache=None; ad.explore_actions=10; ad.plan_actions_used=0
  for step in range(15):
   text=plan_obs(c,goal,mask); acts_list=[GridAction.move(d) for d in ('left','right','up','down')]+[GridAction.click(r,c) for r in range(H) for c in range(W)]+[GridAction.noop(),GridAction.protocol('quit','quit')]
   # trigger adapter through Act using synthetic planning JSON and legal action space names (click ranges)
   resp=ad.Act(agent_pb2.ActRequest(observation=env_pb2.Observation(text_data=text),reactive_action_space=env_pb2.ReactiveEnvironment.ActionSpace(available_actions=[env_pb2.Action(text_data=n) for n in NAMES],is_continuous=False)),None)
   at=resp.action.text_data
   a=GridAction.from_runner(at,c) if not at.startswith('click [') else GridAction.from_runner(at,c)
   if at=='quit': trace.append({'action':'quit','mismatch':sum(1 for r in range(H) for c2 in range(W) if mask[r][c2] and c.cells[r][c2]!=goal.cells[r][c2])}); break
   if a.kind=='unknown' or at.startswith('click ['):
    # range click text from to_runner? our adapter emits click col row; synthetic runner accepts directly
    if at.startswith('click '):
     parts=at.split(); a=GridAction.click(int(parts[2]),int(parts[1]))
    else: a=GridAction.click(0,0)
   if custom: nc,sel=custom.step(c,a,sel)
   elif true_rule: nc=simulate_bridge(true_rule,c,[a],horizon=1)[-1]
   else: nc=c
   trace.append({'action':at,'mismatch_before':sum(1 for r in range(H) for c2 in range(W) if mask[r][c2] and c.cells[r][c2]!=goal.cells[r][c2])})
   c=nc
   if goal_ok(c,goal,mask): ok=True; break
  out[mode]={'reached_goal':ok,'steps':len(trace),'trace':trace,'mode':ad.mode,'survivors':len(ad.plan_cache or []) if hasattr(ad,'plan_cache') else None,'plan_log':ad.plan_log[:6]}
 return {'fixture':name,**out}

def main():
 blue=CRule(controlled=('color','blue'),deltas={k:DIRS[k] for k in DIRS})
 res={}
 # direct path length 3 (blue (2,4)->(2,1)); mask target only
 g=board({(2,1):'blue'}); mask=mask_at([(2,1)]); c=board({(2,4):'blue'}); res['direct']=run_fixture('direct',c,g,mask,true_rule=blue,script_seq=[GridAction.move('left')]*3)
 # detour length4 around wall at (2,3); blue (2,4)->goal(2,1): need up,left,left,left,down? cols 4->1 three left; path up,left,left,left,down length5; use wall at(2,3)
 g=board({(2,1):'blue'}); mask=mask_at([(2,1)]); c=board({(2,4):'blue',(2,3):'wall'}); res['detour']=run_fixture('detour',c,g,mask,true_rule=blue,script_seq=[GridAction.move('up'),GridAction.move('left'),GridAction.move('left'),GridAction.move('left'),GridAction.move('down')])
 # masked goal requires empty cell at (3,3); unhighlighted differs red->green at (5,5)
 g=board({(5,5):'green'}); mask=mask_at([(3,3)]); c=board({(3,3):'blue',(5,5):'red'})
 # blue rule should move blue left away; true transition blue, goal has no blue at 3,3; unhighlighted ignore
 res['masked_required_empty']=run_fixture('masked_required_empty',c,g,mask,true_rule=blue,script_seq=[GridAction.move('left')])
 # unreachable blue enclosed
 g=board({(0,0):'blue'}); mask=mask_at([(0,0)]); c=board({(2,2):'blue',(1,2):'wall',(3,2):'wall',(2,1):'wall',(2,3):'wall'}); res['unreachable']=run_fixture('unreachable',c,g,mask,true_rule=blue,script_seq=[])
 # click to select: click red (2,3), then left moves red to(2,1)
 g=board({(2,0):'red',(4,4):'blue'}); mask=mask_at([(2,0)]); c=board({(4,4):'blue',(2,2):'red'})
 # for known runs use a compatible CRule color blue (incorrect for click-select), demonstrating missing click-select primitive
 res['click_to_select']=run_fixture('click_to_select',c,g,mask,true_rule=CRule(controlled=('color','blue'),deltas={k:DIRS[k] for k in DIRS}),custom=ClickSelect(),script_seq=[GridAction.click(2,2),GridAction.move('left'),GridAction.move('left')])
 Path('reports/phase43-planning-diagnosis/local_controls.json').write_text(json.dumps(res,indent=1,default=str)); print(json.dumps({k:{m:(v[m]['reached_goal'],v[m]['steps']) for m in v if m!='fixture'} for k,v in res.items()},indent=1))
if __name__=='__main__': main()
