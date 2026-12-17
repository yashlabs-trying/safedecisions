"""Synthetic protocol fixtures for prediction/planning/change-detection submission paths before opening tasks."""
from __future__ import annotations
import json, os, tempfile, time
from pathlib import Path
# Configure isolated synthetic log dir before importing adapter module
TMP=Path(tempfile.mkdtemp(prefix='phase39_synth_')); os.environ['PHASE39_TASK_DIR']=str(TMP)
import phase39.full_adapter as fa
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
from phase37.grid import GridObservation, GridAction, EMPTY, MASKED
from phase37.learner import GridLearner
def space(names): return env_pb2.ReactiveEnvironment.ActionSpace(available_actions=[env_pb2.Action(text_data=n) for n in names],is_continuous=False)
def init_ad(ad,task):
 ad.Initialize(agent_pb2.AgentInitializeRequest(config={'env_name':'synthetic','task_name':task,'max_interaction_steps':'100','render_mode':'text','seed':'0'}),None)
 ad.Reset(agent_pb2.AgentResetRequest(initial_observation=env_pb2.Observation(text_data='Welcome')),None)
def act(ad,text,names):
 return ad.Act(agent_pb2.ActRequest(observation=env_pb2.Observation(text_data=text),reactive_action_space=space(names)),None).action.text_data
def feedback(ad,prev,action,cur,reward=0,term=False):
 ad.Feedback(agent_pb2.FeedbackRequest(previous_observation=env_pb2.Observation(text_data=prev),action=env_pb2.Action(text_data=action),current_observation=env_pb2.Observation(text_data=cur),reward=reward,is_terminal=term,info={}),None)
def test_planning():
 ad=fa.FullAuditAdapterServicer(); init_ad(ad,'planning'); ad.phase='interactive'; ad.current_grid=GridObservation.from_rows([[EMPTY]])
 names=['left','right','up','down','click [0-15] [0-15]','noop','quit']
 obs=json.dumps({'render':[[EMPTY,EMPTY],[EMPTY,EMPTY]],'goal':[['red',EMPTY],[EMPTY,'blue']],'highlight_mask':[[1,1],[1,1]]})
 a0=act(ad,obs,names); feedback(ad,obs,a0,obs,0,False); a1=act(ad,obs,names); feedback(ad,obs,a1,'quit',0,True)
 ok=a0=='noop' and a1=='quit' and ad.submissions==1 and ad.outcome.get('status')=='submitted'
 return {'cases':3,'passed':int(a0=='noop')+int(a1=='quit')+int(ad.submissions==1),'actions':[a0,a1],'outcome':dict(ad.outcome)}
def test_change_detection():
 ad=fa.FullAuditAdapterServicer(); init_ad(ad,'cd'); ad.phase='cd_test'; names=['left','right','up','down','click [0-15] [0-15]','noop','quit']
 obs='Welcome change detection'
 seq=[]
 for i in range(3): a=act(ad,obs,names); seq.append(a); feedback(ad,obs,a,obs,0,False)
 a_found=act(ad,obs,names+['I found the change!']); seq.append(a_found); feedback(ad,obs,a_found,obs,0,False)
 a_choose=act(ad,obs,['choose_frame_0','choose_frame_1','Submit choice','quit']); seq.append(a_choose); feedback(ad,obs,a_choose,obs,0,False)
 a_sub=act(ad,obs,['choose_frame_0','choose_frame_1','Submit choice','quit']); seq.append(a_sub); feedback(ad,obs,a_sub,'The environment has changed!',1,True)
 ok=(seq[:3]==['noop']*3 and a_found=='I found the change!' and a_choose=='choose_frame_0' and a_sub=='Submit choice' and ad.submissions==1 and ad.score==1.0)
 return {'cases':7,'passed':sum([seq[:3]==['noop']*3,a_found=='I found the change!',a_choose=='choose_frame_0',a_sub=='Submit choice',ad.submissions==1,ad.score==1.0,int(ad.outcome.get('scored',False))]),'actions':seq,'score':ad.score,'outcome':dict(ad.outcome)}
def test_mfp_prediction():
 # automatic GridLearner on single moving object (global motion) fixture; learns and predicts masked final unique choice
 H,W=4,4
 def board(pos):
  rows=[[EMPTY for _ in range(W)] for _ in range(H)]; rows[pos[0]][pos[1]]='red'; return GridObservation.from_rows(rows)
 l=GridLearner(); start=(2,2); l.initial_grid=board(start)
 for act,(dr,dc) in [('left',(0,-1)),('right',(0,1)),('up',(-1,0)),('down',(1,0))]:
  b=board(start); after=board((start[0]+dr,start[1]+dc)); l.observe(b,GridAction.move(act),after)
 for act,pos in [('left',(2,0)),('right',(2,3)),('up',(0,2)),('down',(3,2))]: l.observe(board(pos),GridAction.move(act),board(pos))
 l.fit(); init=board((1,1)); actions=[GridAction.move('right'),GridAction.move('right')] # final pos(1,3)
 # mask cell (1,3); choices 1x1 red/empty
 frows=board((1,3)).rows(); frows[1][3]=MASKED; masked=GridObservation.from_rows(frows); choices=[GridObservation.from_rows([[EMPTY]]),GridObservation.from_rows([['red']])]
 ad=fa.FullAuditAdapterServicer(); init_ad(ad,'mfp'); ad.task_name='mfp'; ad.learner=l; ad.mfp_frames=[init,masked]; ad.mfp_actions=actions; ad.mfp_choices=choices; ad.last_video='1/1'
 try: resp=ad._mfp_submit(['choose_option_0','choose_option_1'],['choose_option_0','choose_option_1']); action=resp.action.text_data
 except Exception as exc: action='EXC:'+type(exc).__name__
 feedback(ad,json.dumps(masked.rows()),action,'red',1,True)
 ok=(action=='choose_option_1' and ad.submissions==1 and ad.score==1.0 and ad.outcome.get('scored'))
 return {'cases':4,'passed':int(action=='choose_option_1')+int(ad.submissions==1)+int(ad.score==1.0)+int(bool(ad.outcome.get('scored'))),'action':action,'score':ad.score,'outcome':dict(ad.outcome)}
if __name__=='__main__':
 out={'planning':test_planning(),'change_detection':test_change_detection(),'masked_frame_prediction':test_mfp_prediction()}
 out['totals']={'cases':sum(v['cases'] for v in out.values()),'passed':sum(v['passed'] for v in out.values())}
 Path('reports/autumnbench-full-audit/raw/synthetic_protocol_qualification.json').write_text(json.dumps(out,indent=1,default=str))
 print(json.dumps(out,indent=1,default=str))
