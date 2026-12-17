"""Official MARAProtocol adapter for full AutumnBench public audit.
Automatic Phase37 GridLearner only; no Phase38 offline diagnostic rule. Planning/CD have no learned solver;
they implement minimal protocol-compliant legal interaction/submission paths and record capability gaps."""
from __future__ import annotations
import json, os, sys, time
from pathlib import Path
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
from phase37.grid import GridObservation, GridAction, MASKED
from phase37.learner import GridLearner
TASK_DIR=Path(os.environ.get('PHASE39_TASK_DIR','/tmp/phase39_task'))
TASK_DIR.mkdir(parents=True,exist_ok=True)
EXPLORE_PLAN=[('move','left'),('move','right'),('move','up'),('move','down'),('click',(3,7)),('click',(8,2)),('move','left'),('move','right'),('move','up'),('move','down'),('protocol','go-to-test')]
class Phase39Unknown(RuntimeError): pass
def _parse_json_after(text,marker='{'):
    i=text.find(marker)
    if i<0: return None
    try: return json.JSONDecoder().raw_decode(text[i:])[0]
    except Exception: return None
def parse_interactive_grid(text):
    i=text.find('[[')
    if i<0: return None
    try:
        d=json.JSONDecoder().raw_decode(text[i:])[0]
        if isinstance(d,list): return GridObservation.from_runner_rows(d)
    except Exception: pass
    return None
def parse_mfp_obs(text):
    i=text.find('{"video_location"')
    if i<0: i=text.find('{')
    if i<0: return None
    try: return json.JSONDecoder().raw_decode(text[i:])[0]
    except Exception: return None
def parse_planning_obs(text):
    i=text.find('{"render"')
    if i<0: i=text.find('{')
    if i<0: return None
    try:
        d=json.JSONDecoder().raw_decode(text[i:])[0]
        if isinstance(d,dict) and 'render' in d and 'goal' in d and 'highlight_mask' in d: return d
    except Exception: pass
    return None
class FullAuditAdapterServicer:
    def __init__(self):
        self.learner=GridLearner(); self.current_grid=None; self.pending_action=None; self.phase='init'; self.plan_i=0
        self.mfp_frames=[]; self.mfp_actions=[]; self.mfp_choices=None; self.last_video=None
        self.events=[]; self.explore_actions=0; self.resets=0; self.phase_changes=0; self.submissions=0; self.score=0.0
        self.task_name='mfp'; self.planning_action_issued=0; self.cd_phase_steps=0; self.cd_action_issued=0; self.cd_frame_selected=False
        self.t_initialize=None; self.t_reset=None; self.t_enter_test=None; self.t_predict=None; self.t_submit=None; self.t_end=None
        self.outcome={'status':'running','family_gap':None,'submission':None,'reason':None}
    def _log(self,event,**kw):
        row={'event':event,'epoch':time.time(),'phase':self.phase,'explore_actions':self.explore_actions,'resets':self.resets,'phase_changes':self.phase_changes,'submissions':self.submissions,'task_name':self.task_name,**kw}
        self.events.append(row)
        with (TASK_DIR/'adapter_events.jsonl').open('a') as f: f.write(json.dumps(row,default=str)+'\n')
    def _write_outcome(self):
        (TASK_DIR/'adapter_outcome.json').write_text(json.dumps(self.outcome,indent=1,default=str))
    def Initialize(self,request,context):
        self.config=dict(request.config); self.task_name=self.config.get('task_name','mfp'); self.t_initialize=time.time()
        self._log('agent_initialize',config={k:self.config.get(k) for k in ('env_name','task_name','max_interaction_steps','render_mode','seed')})
        return agent_pb2.AgentInitializeResponse(success=True,agent_id='autumn_full_audit_adapter')
    def Reset(self,request,context):
        self.t_reset=time.time(); self.learner=GridLearner(); self.current_grid=parse_interactive_grid(getattr(request.initial_observation,'text_data','') or '')
        self.pending_action=None; self.phase='interactive'; self.plan_i=0; self.mfp_frames=[]; self.mfp_actions=[]; self.mfp_choices=None; self.last_video=None
        self.explore_actions=0; self.resets=0; self.phase_changes=0; self.submissions=0; self.score=0.0; self.planning_action_issued=0; self.cd_phase_steps=0; self.cd_action_issued=0; self.cd_frame_selected=False
        if self.current_grid is not None: self.learner.initial_grid=self.current_grid
        self._log('agent_reset',grid_size=[self.current_grid.height,self.current_grid.width] if self.current_grid else None)
        return agent_pb2.AgentResetResponse(success=True)
    def _parse_mfp_frame(self,text):
        data=parse_mfp_obs(text)
        if not data or 'render' not in data: return False
        grid=GridObservation.from_runner_rows(data['render']); loc=str(data.get('video_location',''))
        if loc and loc!=self.last_video:
            self.last_video=loc; self.mfp_frames.append(grid)
            if len(self.mfp_frames)>1:
                act=data.get('action_took'); ga=GridAction.from_runner(str(act),grid) if act not in (None,'start') else None
                if ga is not None: self.mfp_actions.append(ga)
        if isinstance(data.get('choices'),list): self.mfp_choices=[GridObservation.from_runner_rows(c) for c in data['choices']]
        return True
    def _mfp_submit(self,choices,names):
        self.learner.fit(); self.t_predict=time.time()
        if not self.mfp_frames or self.mfp_choices is None:
            self._unresolved('missing_mfp_frames_or_choices',{'frames':len(self.mfp_frames),'choices':self.mfp_choices is not None}); raise Phase39Unknown('unresolved')
        res=self.learner.predict_mfp(self.mfp_frames[0],self.mfp_actions,self.mfp_frames[-1],self.mfp_choices)
        rec={'task_id':self.config.get('env_name'),'family':'masked_frame_prediction','n_frames':len(self.mfp_frames),'n_actions':len(self.mfp_actions),'typed_actions':[a.to_runner(self.mfp_frames[0]) if a.kind!='unknown' else a.text for a in self.mfp_actions],'candidate_count':len(self.learner.candidates),'survivors':len(self.learner.survivors),'eliminations':len(self.learner.eliminations),'prediction':res,'available_choices':names,'recorded_epoch':time.time()}
        (TASK_DIR/'prediction_record.json').write_text(json.dumps(rec,indent=1,default=str))
        if res.get('status')=='SELECTED':
            idx=int(res['choice']); txt=f'choose_option_{idx}'
            if txt in names:
                self.submissions+=1; self.t_submit=time.time(); self.outcome.update({'status':'submitted','submission':txt,'reason':'unique_choice','evidence':res,'family_gap':None}); self._write_outcome()
                self._log('submission',action=txt,evidence=res.get('competing_explanations')); return agent_pb2.ActResponse(action=env_pb2.Action(text_data=txt))
            self._unresolved('chosen_option_not_legal',{'choice':idx,'names':names}); raise Phase39Unknown('chosen_option_not_legal')
        self._unresolved('learner_returned_UNKNOWN',rec); raise Phase39Unknown('learner UNKNOWN at masked prediction')
    def _unresolved(self,reason,payload):
        self.outcome.update({'status':'UNKNOWN','reason':reason,'evidence':payload,'family_gap':'mfp_grid_learner_cannot_represent_world' if self.task_name=='mfp' else 'no_learned_solver'}); self._write_outcome(); self._log('UNRESOLVED',reason=reason)
    def Act(self,request,context):
        text=getattr(request.observation,'text_data','') or ''; acts=list(request.reactive_action_space.available_actions); names=[a.text_data for a in acts]
        # MFP test phase
        if self.task_name in ('mfp','masked_frame_prediction','masked_frame_prediction'.replace('masked_frame_prediction','mfp')):
            mfp_like=('step' in names) or any(n.startswith('choose_option_') for n in names) or ('"video_location"' in text)
            if mfp_like:
                if self.phase!='mfp_test': self.phase_changes+=1; self.t_enter_test=self.t_enter_test or time.time()
                self.phase='mfp_test'; self._parse_mfp_frame(text)
                choices=[n for n in names if n.startswith('choose_option_')]
                if choices: return self._mfp_submit(choices,names)
                if 'step' in names:
                    self.pending_action=GridAction.protocol('mfp_step','step'); return agent_pb2.ActResponse(action=env_pb2.Action(text_data='step'))
                if 'rewind' in names: return agent_pb2.ActResponse(action=env_pb2.Action(text_data='rewind'))
                self._unresolved('unsupported_mfp_action_space',{'names':names}); raise Phase39Unknown('unsupported_mfp_action_space')
        # Planning test phase
        pdata=parse_planning_obs(text)
        if self.task_name=='planning' and (pdata is not None or self.phase=='planning_test'):
            if self.phase!='planning_test': self.phase_changes+=1; self.t_enter_test=self.t_enter_test or time.time(); self.phase='planning_test'
            self.outcome['family_gap']='planning_no_learned_solver_minimal_protocol_policy'
            if self.planning_action_issued==0 and 'noop' in names:
                self.planning_action_issued+=1; self.pending_action=GridAction.noop(); self.explore_actions+=1; self._log('planning_test_noop',names=names); return agent_pb2.ActResponse(action=env_pb2.Action(text_data='noop'))
            if 'quit' in names:
                self.planning_action_issued+=1; self.pending_action=GridAction.protocol('quit','quit'); self.submissions+=1; self.t_submit=time.time(); self.outcome.update({'status':'submitted','submission':'quit','reason':'no_planning_solver_quit_zero'}); self._write_outcome(); self._log('planning_test_quit',names=names); return agent_pb2.ActResponse(action=env_pb2.Action(text_data='quit'))
            # fallback legal first non-reset action
            for n in names:
                if n not in ('reset',): return agent_pb2.ActResponse(action=env_pb2.Action(text_data=n))
            self._unresolved('planning_no_legal_action',{'names':names}); raise Phase39Unknown('planning_no_legal_action')
        # Change detection test phase (interactive CD challenge after go-to-test)
        if self.task_name in ('cd','change_detection'):
            # Interactive exploration has go-to-test; CD challenge action space omits it.
            if self.phase=='interactive' and 'go-to-test' not in names and self.plan_i>=1:
                self.phase_changes+=1; self.t_enter_test=self.t_enter_test or time.time(); self.phase='cd_test'; self.plan_i=0
            if self.phase=='cd_test' or ('I found the change!' in names) or any(n.startswith('choose_frame_') for n in names) or ('Submit choice' in names):
                if self.phase!='cd_test': self.phase_changes+=1; self.t_enter_test=self.t_enter_test or time.time(); self.phase='cd_test'
                self.outcome['family_gap']='change_detection_no_learned_solver_minimal_protocol_policy'
                if 'Submit choice' in names and self.cd_frame_selected:
                    self.submissions+=1; self.t_submit=time.time(); self.outcome.update({'status':'submitted','submission':'Submit choice','reason':'naive_frame0_after_wait'}); self._write_outcome(); self._log('cd_submit',names=names); return agent_pb2.ActResponse(action=env_pb2.Action(text_data='Submit choice'))
                if any(n.startswith('choose_frame_') for n in names):
                    target='choose_frame_0' if 'choose_frame_0' in names else next(n for n in names if n.startswith('choose_frame_'))
                    self.cd_frame_selected=True; self._log('cd_choose_frame',action=target,names=names); return agent_pb2.ActResponse(action=env_pb2.Action(text_data=target))
                if 'I found the change!' in names and self.cd_action_issued==0:
                    self.cd_action_issued=1; self._log('cd_found_change',names=names); return agent_pb2.ActResponse(action=env_pb2.Action(text_data='I found the change!'))
                if 'noop' in names and self.cd_phase_steps<3:
                    self.cd_phase_steps+=1; self.pending_action=GridAction.noop(); self.explore_actions+=1; return agent_pb2.ActResponse(action=env_pb2.Action(text_data='noop'))
                if 'I found the change!' in names:
                    self.cd_action_issued=1; return agent_pb2.ActResponse(action=env_pb2.Action(text_data='I found the change!'))
                if 'quit' in names:
                    self.submissions+=1; self.t_submit=time.time(); self.outcome.update({'status':'submitted','submission':'quit','reason':'cd_no_legal_detection_quit'}); self._write_outcome(); return agent_pb2.ActResponse(action=env_pb2.Action(text_data='quit'))
                self._unresolved('cd_no_legal_action',{'names':names}); raise Phase39Unknown('cd_no_legal_action')
        # Interactive exploration (all families), same fixed public exploration plan as pilot
        if self.phase not in ('interactive','init'): self.phase='interactive'
        grid=parse_interactive_grid(text)
        if grid is not None: self.current_grid=grid
        if self.current_grid is None:
            self._unresolved('cannot_parse_interactive_grid',{'names':names,'text_prefix':text[:120]}); raise Phase39Unknown('cannot_parse_interactive_grid')
        if self.plan_i>=len(EXPLORE_PLAN): self._log('exploration_plan_exhausted',names=names)
        kind,arg=EXPLORE_PLAN[min(self.plan_i,len(EXPLORE_PLAN)-1)]
        if kind=='move':
            ga=GridAction.move(arg)
            if arg not in names:
                if 'go-to-test' in names: ga=GridAction.protocol('go_to_test','go-to-test')
                elif 'noop' in names: ga=GridAction.noop()
                else: self._unresolved('planned_action_not_legal',{'want':arg,'names':names}); raise Phase39Unknown('planned_action_not_legal')
        elif kind=='protocol':
            ga=GridAction.protocol('go_to_test','go-to-test') if 'go-to-test' in names else GridAction.protocol('quit','quit')
        else:
            row,col=arg; click_actions=[a for a in acts if a.text_data.startswith('click')]; chosen=None
            for a in click_actions:
                m=a.text_data
                if m.startswith('click [') and ']' in m:
                    try: chosen=GridAction.click_from_runner_range(m,row,col,self.current_grid); break
                    except Exception: continue
                else:
                    parts=m.split()
                    if len(parts)==3 and parts[1].isdigit() and parts[2].isdigit():
                        ga2=GridAction.from_runner(m)
                        if ga2.row==row and ga2.col==col: chosen=GridAction.click(row,col); break
            if chosen is None:
                if click_actions:
                    m=click_actions[0].text_data
                    if m.startswith('click [') and ']' in m:
                        try: chosen=GridAction.click_from_runner_range(m,min(row,self.current_grid.height-1),min(col,self.current_grid.width-1),self.current_grid)
                        except Exception: chosen=GridAction.click(0,0)
                    else: chosen=GridAction.click(0,0)
                else: self._unresolved('no_click_action_available',{'names':names}); raise Phase39Unknown('no_click_action_available')
            ga=chosen
        self.pending_action=ga; self.plan_i+=1; runner_text=ga.to_runner(self.current_grid); self.explore_actions+=1
        self._log('interactive_action',internal_kind=ga.kind,row=ga.row,col=ga.col,runner_text=runner_text,names=names)
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data=runner_text))
    def Feedback(self,request,context):
        action_text=getattr(request.action,'text_data',''); reward=float(getattr(request,'reward',0) or 0); is_term=int(getattr(request,'is_terminal',False))
        prev=getattr(request.previous_observation,'text_data','') or ''; cur=getattr(request.current_observation,'text_data','') or ''
        # interactive transition evidence for automatic GridLearner
        if self.pending_action is not None and self.phase in ('interactive','init'):
            before=parse_interactive_grid(prev) or self.current_grid; after=parse_interactive_grid(cur)
            if before is not None and after is not None:
                a=self.pending_action
                if a.kind=='reset': self.learner.reset(after); self.resets+=1
                elif a.kind in ('move_left','move_right','move_up','move_down','click','noop'):
                    try: self.learner.observe(before,a,after); self.current_grid=after
                    except Exception as exc: self._log('observe_error',error=str(exc),action=a.text)
            self.pending_action=None
        # Enter test phases from feedback
        if self.task_name=='mfp' and ('"video_location"' in cur): self.phase='mfp_test'; self._parse_mfp_frame(cur)
        if self.task_name=='planning' and parse_planning_obs(cur) is not None:
            if self.phase!='planning_test': self.phase_changes+=1; self.t_enter_test=self.t_enter_test or time.time(); self.phase='planning_test'
        if self.task_name in ('cd','change_detection'):
            # CD challenge prompt/observations after interactive go-to-test
            if self.phase=='interactive' and ('change' in cur.lower() or 'detect the change' in cur.lower() or '{"' in cur and 'render' in cur):
                # don't prematurely set unless actions indicated; detect at next Act if action space has I found/choose
                pass
        if reward!=0 and self.submissions:
            self.score+=reward; self._log('scored_feedback',action=action_text,reward=reward,is_terminal=is_term)
            self.outcome['reward']=reward; self.outcome['scored']=True; self._write_outcome()
        return agent_pb2.FeedbackResponse(acknowledged=True)
    def EndEpisode(self,request,context):
        total=float(getattr(request,'total_reward',0) or 0); self.score=total; self.t_end=time.time()
        self.outcome.update({'reward':total,'scored':True,'episode_success':bool(getattr(request,'success',False)),'num_steps':getattr(request,'num_steps',None),'explore_actions':self.explore_actions,'mfp_steps':len(self.mfp_frames)-1 if self.mfp_frames else 0,'mfp_frames':len(self.mfp_frames),'resets':self.resets,'phase_changes':self.phase_changes,'submissions':self.submissions,'elapsed':self.t_end-(self.t_initialize or self.t_end)})
        self._write_outcome(); self._log('end_episode',score=total,num_steps=getattr(request,'num_steps',None)); return agent_pb2.EndEpisodeResponse(acknowledged=True)
    def Close(self,request,context):
        self._log('agent_close'); return agent_pb2.AgentCloseResponse(success=True)
