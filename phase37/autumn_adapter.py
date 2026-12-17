"""Official AutumnBench MARA adapter for frozen Phase37 grid interface.
Adapter only translates public observations/actions/answers; no hidden rules/answers are read."""
from __future__ import annotations
import json, os, sys, time
from pathlib import Path
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
from phase37.grid import GridObservation, GridAction, MASKED, UNKNOWN
from phase37.learner import GridLearner
LOG_DIR=Path('/Users/harshvardhansinghshekhawat/autumnbench-pilot/phase37_pilot')
LOG_DIR.mkdir(parents=True,exist_ok=True)
EXPLORE_PLAN=[('move','left'),('move','right'),('move','up'),('move','down'),
              ('click',(3,7)),('click',(8,2)),
              ('move','left'),('move','right'),('move','up'),('move','down'),
              ('protocol','go-to-test')]
class Phase37Unknown(RuntimeError): pass
def _parse_json_after(text,marker='{'):
    i=text.find(marker)
    if i<0: return None
    try: return json.JSONDecoder().raw_decode(text[i:])[0]
    except Exception: return None
def parse_interactive_grid(text):
    i=text.find('[[')
    if i<0: return None
    try:
        data=json.JSONDecoder().raw_decode(text[i:])[0]
        if isinstance(data,list): return GridObservation.from_runner_rows(data)
    except Exception: pass
    return None
def parse_mfp_obs(text):
    # find JSON object containing video_location (instruction prefix may precede)
    i=text.find('{"video_location"')
    if i<0: i=text.find('{')
    if i<0: return None
    try: return json.JSONDecoder().raw_decode(text[i:])[0]
    except Exception: return None
class Phase37GridAdapterServicer:
    def __init__(self):
        self.learner=GridLearner(); self.current_grid=None; self.pending_action=None; self.phase='init'; self.plan_i=0
        self.mfp_frames=[]; self.mfp_actions=[]; self.mfp_choices=None; self.mfp_final_data=None; self.last_video=None
        self.events=[]; self.reset_count=0; self.explore_actions=0; self.mfp_steps=0; self.submissions=0; self.score=None
        self.t_initialize=None; self.t_reset=None; self.t_start_predict=None
    def _log(self,event,**kw):
        row={'event':event,'epoch':time.time(),'phase':self.phase,'explore_actions':self.explore_actions,'mfp_steps':self.mfp_steps,'resets':self.reset_count,'submissions':self.submissions,**kw}
        self.events.append(row)
        with (LOG_DIR/'adapter_events.jsonl').open('a') as f: f.write(json.dumps(row,default=str)+'\n')
    def Initialize(self,request,context):
        self.config=dict(request.config); self.t_initialize=time.time()
        self._log('agent_initialize',config={k:self.config.get(k) for k in ('env_name','task_name','max_interaction_steps','render_mode','seed')})
        return agent_pb2.AgentInitializeResponse(success=True,agent_id='autumn_phase37_grid_adapter')
    def Reset(self,request,context):
        self.t_reset=time.time(); self.learner=GridLearner(); self.current_grid=parse_interactive_grid(getattr(request.initial_observation,'text_data','') or '')
        self.pending_action=None; self.phase='interactive'; self.plan_i=0; self.mfp_frames=[]; self.mfp_actions=[]; self.mfp_choices=None; self.mfp_final_data=None; self.last_video=None
        if self.current_grid is not None: self.learner.initial_grid=self.current_grid
        self._log('agent_reset',grid_size=[self.current_grid.height,self.current_grid.width] if self.current_grid else None,text_len=len(getattr(request.initial_observation,'text_data','') or ''))
        return agent_pb2.AgentResetResponse(success=True)
    def _parse_mfp_frame(self,text):
        data=parse_mfp_obs(text)
        if not data or 'render' not in data: return False
        render=data['render']; grid=GridObservation.from_runner_rows(render)
        loc=str(data.get('video_location',''))
        if loc!=self.last_video and loc:
            self.last_video=loc; self.mfp_frames.append(grid)
            act=data.get('action_took')
            if len(self.mfp_frames)>1:
                ga=GridAction.from_runner(str(act),grid) if act not in (None,'start') else None
                if ga is not None: self.mfp_actions.append(ga)
        self.mfp_final_data=data
        if 'choices' in data and isinstance(data['choices'],list):
            self.mfp_choices=[GridObservation.from_runner_rows(c) for c in data['choices']]
        return True
    def Act(self,request,context):
        text=getattr(request.observation,'text_data','') or ''
        acts=list(request.reactive_action_space.available_actions); names=[a.text_data for a in acts]
        # MFP test phase if choices action / step / video JSON present
        mfp_like=('step' in names) or any(n.startswith('choose_option_') for n in names) or ('"video_location"' in text)
        if mfp_like:
            self.phase='mfp'; self._parse_mfp_frame(text)
            choices=[n for n in names if n.startswith('choose_option_')]
            if choices:
                self.t_start_predict=time.time()
                return self._submit_or_unknown(choices, names)
            if 'step' in names:
                self.pending_action=GridAction.protocol('mfp_step','step'); self.mfp_steps+=1
                return agent_pb2.ActResponse(action=env_pb2.Action(text_data='step'))
            if 'rewind' in names: return agent_pb2.ActResponse(action=env_pb2.Action(text_data='rewind'))
            # unknown MFP action space -> UNKNOWN without guessing
            self._save_unresolved('unsupported_mfp_action_space',{'available_actions':names}); raise Phase37Unknown('unsupported_mfp_action_space')
        # interactive phase
        self.phase='interactive'
        grid=parse_interactive_grid(text)
        if grid is not None: self.current_grid=grid
        if self.current_grid is None:
            self._save_unresolved('cannot_parse_interactive_grid',{'available_actions':names,'text_prefix':text[:120]}); raise Phase37Unknown('cannot_parse_interactive_grid')
        # choose next planned public action
        if self.plan_i>=len(EXPLORE_PLAN):
            self._log('exploration_plan_exhausted',available_actions=names)
        kind,arg=EXPLORE_PLAN[min(self.plan_i,len(EXPLORE_PLAN)-1)]
        if kind=='move':
            ga=GridAction.move(arg)
            if arg not in names:
                if 'go-to-test' in names: ga=GridAction.protocol('go_to_test','go-to-test')
                elif 'noop' in names: ga=GridAction.noop()
                else: self._save_unresolved('planned_action_not_legal',{'want':arg,'available':names}); raise Phase37Unknown('planned_action_not_legal')
        elif kind=='protocol':
            if 'go-to-test' not in names:
                self._log('go_to_test_unavailable',available=names); ga=GridAction.protocol('quit','quit')
            else: ga=GridAction.protocol('go_to_test','go-to-test')
        else:  # click(row,col)
            row,col=arg; click_actions=[a for a in acts if a.text_data.startswith('click')]
            chosen=None
            for a in click_actions:
                m=a.text_data
                if m.startswith('click [') and ']' in m:
                    try: chosen=GridAction.click_from_runner_range(m,row,col,self.current_grid); break
                    except Exception: continue
                else:
                    parts=m.split()
                    if len(parts)==3 and parts[1].isdigit() and parts[2].isdigit():
                        if GridAction.from_runner(m).row==row and GridAction.from_runner(m).col==col: chosen=GridAction.click(row,col); break
            if chosen is None:
                # pick a legal runner click/range with row != col preserving adapter translation
                if click_actions:
                    m=click_actions[0].text_data
                    if m.startswith('click [') and ']' in m:
                        try: chosen=GridAction.click_from_runner_range(m,min(row,self.current_grid.height-1),min(col,self.current_grid.width-1),self.current_grid)
                        except Exception: chosen=GridAction.click(0,0)
                    else: chosen=GridAction.click(0,0)
                else:
                    self._save_unresolved('no_click_action_available',{'available':names}); raise Phase37Unknown('no_click_action_available')
            ga=chosen
        self.pending_action=ga; self.plan_i+=1
        runner_text=ga.to_runner(self.current_grid)
        self.explore_actions+=1; self._log('interactive_action',internal_kind=ga.kind,row=ga.row,col=ga.col,runner_text=runner_text,grid_size=[self.current_grid.height,self.current_grid.width],available_actions=names)
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data=runner_text))
    def _submit_or_unknown(self,choices,names):
        self.learner.fit()
        if not self.mfp_frames or self.mfp_choices is None:
            self._save_unresolved('missing_mfp_frames_or_choices',{'frames':len(self.mfp_frames),'names':names}); raise Phase37Unknown('missing_mfp_frames_or_choices')
        initial=self.mfp_frames[0]; final=self.mfp_frames[-1]; actions=self.mfp_actions
        res=self.learner.predict_mfp(initial,actions,final,self.mfp_choices)
        record={'task_id':'2ARJ7','program':'7WWW9','env_id':'7WWW9_interactive_mfp','phase':'mfp_prediction','n_frames':len(self.mfp_frames),'n_actions':len(actions),'typed_actions':[a.to_runner(initial) if a.kind not in ('unknown',) else a.text for a in actions],'candidate_survivors':[c.describe() for c in self.learner.survivors],'eliminations_count':len(self.learner.eliminations),'prediction':res,'choices_available':names,'evidence_recorded_epoch':time.time()}
        (LOG_DIR/'prediction_record.json').write_text(json.dumps(record,indent=1,default=str,ensure_ascii=False))
        if res.get('status')=='SELECTED':
            idx=int(res['choice']); action_text=f'choose_option_{idx}'
            if action_text not in names:
                self._save_unresolved('chosen_option_not_legal',{'choice':idx,'available':names,'prediction':res}); raise Phase37Unknown('chosen_option_not_legal')
            self.submissions+=1; self._log('submission',selected_option=idx,action_text=action_text,explanation=res.get('competing_explanations'))
            return agent_pb2.ActResponse(action=env_pb2.Action(text_data=action_text))
        self._save_unresolved('learner_returned_UNKNOWN',record); raise Phase37Unknown('Phase37 learner UNKNOWN at masked prediction')
    def _save_unresolved(self,reason,payload):
        (LOG_DIR/'first_unresolved.json').write_text(json.dumps({'reason':reason,'task_id':'2ARJ7','program':'7WWW9','payload':payload,'phase':self.phase,'explore_actions':self.explore_actions,'mfp_steps':self.mfp_steps,'resets':self.reset_count,'submissions':self.submissions,'epoch':time.time()},indent=1,default=str,ensure_ascii=False))
        self._log('UNRESOLVED',reason=reason)
    def Feedback(self,request,context):
        action_text=getattr(request.action,'text_data',''); reward=float(getattr(request,'reward',0) or 0); is_term=int(getattr(request,'is_terminal',False))
        prev=getattr(request.previous_observation,'text_data','') or ''; cur=getattr(request.current_observation,'text_data','') or ''
        if self.pending_action is not None and self.phase=='interactive':
            before=parse_interactive_grid(prev) or self.current_grid; after=parse_interactive_grid(cur)
            if before is not None and after is not None:
                a=self.pending_action
                if a.kind=='reset': self.learner.reset(after); self.reset_count+=1
                else:
                    try:
                        self.learner.observe(before,a,after); self.current_grid=after
                    except Exception as exc:
                        self._log('observe_error',error=str(exc),action=a.text)
            self.pending_action=None
        if ('"video_location"' in cur) or ('"choices"' in cur):
            self.phase='mfp'; self._parse_mfp_frame(cur)
        if reward!=0 and self.submissions:
            self.score=reward; self._log('scored_feedback',reward=reward,is_terminal=is_term)
        return agent_pb2.FeedbackResponse(acknowledged=True)
    def EndEpisode(self,request,context):
        self.score=float(getattr(request,'total_reward',0) or 0)
        (LOG_DIR/'outcome.json').write_text(json.dumps({'task_id':'2ARJ7','program':'7WWW9','env_id':'7WWW9_interactive_mfp','score':self.score,'num_steps':getattr(request,'num_steps',None),'success':bool(getattr(request,'success',False)),'explore_actions':self.explore_actions,'mfp_steps':self.mfp_steps,'resets':self.reset_count,'submissions':self.submissions,'phase':self.phase,'epoch':time.time()},indent=1))
        self._log('end_episode',score=self.score,num_steps=getattr(request,'num_steps',None))
        return agent_pb2.EndEpisodeResponse(acknowledged=True)
    def Close(self,request,context):
        self._log('agent_close'); return agent_pb2.AgentCloseResponse(success=True)
