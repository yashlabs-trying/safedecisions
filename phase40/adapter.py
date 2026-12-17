"""Phase40 official MARAProtocol adapter. Arms: A=frozen previous baseline (Phase39 full_adapter),
B=Phase40 Arm C bridge on identical fixed exploration trace, C=live Arm C bridge with legal probes."""
from __future__ import annotations
import json, os, time
from pathlib import Path
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
from phase37.grid import GridObservation, GridAction, MASKED, EMPTY, UNKNOWN
from phase39.learn import Episode
from phase39.full_adapter import FullAuditAdapterServicer, Phase39Unknown, parse_interactive_grid, parse_mfp_obs, EXPLORE_PLAN
from phase40.c_bridge import fit_bridge, simulate_bridge, choose_probe_bridge, _components
TASK_DIR=Path(os.environ.get('PHASE40_TASK_DIR',os.environ.get('PHASE39_TASK_DIR','/tmp/phase40_task')))
TASK_DIR.mkdir(parents=True,exist_ok=True)
MAX_EXPLORE_ACTIONS=100
MAX_PROBES=3
FIXED_PREFIX=EXPLORE_PLAN[:10]
class Phase40Unknown(RuntimeError): pass

class Phase40AdapterServicer:
    def __init__(self,arm=None):
        self.arm=arm or os.environ.get('PHASE40_ARM','C')
        self._baseline=FullAuditAdapterServicer() if self.arm=='A' else None
        self.task_name='mfp'; self.phase='init'; self.current_grid=None; self.pending_action=None
        self.plan_i=0; self.episodes=[]; self.episode=None; self.explore_actions=0; self.resets=0; self.probes=[]; self.probe_queue=[]
        self.mfp_frames=[]; self.mfp_actions=[]; self.mfp_choices=None; self.last_video=None; self.submissions=0; self.score=0.0
        self.outcome={'status':'running','family_gap':None,'submission':None,'reason':None}; self.t_initialize=None; self.t_reset=None; self.t_enter_test=None; self.t_predict=None; self.t_submit=None; self.t_end=None; self.trace=[]
        self.config={}
    # ----- delegation for frozen A -----
    def Initialize(self,request,context):
        if self._baseline: return self._baseline.Initialize(request,context)
        self.config=dict(request.config); self.task_name=self.config.get('task_name','mfp'); self.t_initialize=time.time()
        return agent_pb2.AgentInitializeResponse(success=True,agent_id='autumn_phase40_adapter_'+self.arm)
    def Reset(self,request,context):
        if self._baseline: return self._baseline.Reset(request,context)
        self.t_reset=time.time(); self.current_grid=parse_interactive_grid(getattr(request.initial_observation,'text_data','') or ''); self.pending_action=None; self.phase='interactive'; self.plan_i=0
        self.episodes=[]; self.episode=None; self.explore_actions=0; self.resets=0; self.probes=[]; self.probe_queue=[]
        self.mfp_frames=[]; self.mfp_actions=[]; self.mfp_choices=None; self.last_video=None; self.submissions=0; self.score=0.0; self.trace=[]
        if self.current_grid is not None:
            self.episode=Episode(self.current_grid,[],[self.current_grid]); self.episodes=[self.episode]
        self._log('agent_reset',grid_size=[self.current_grid.height,self.current_grid.width] if self.current_grid else None)
        return agent_pb2.AgentResetResponse(success=True)
    # ----- logging -----
    def _log(self,event,**kw):
        row={'event':event,'epoch':time.time(),'phase':self.phase,'explore_actions':self.explore_actions,'resets':self.resets,'submissions':self.submissions,'arm':self.arm,'task_name':self.task_name,**kw}
        with (TASK_DIR/'adapter_events.jsonl').open('a') as f: f.write(json.dumps(row,default=str)+'\n')
    def _write_outcome(self):
        (TASK_DIR/'adapter_outcome.json').write_text(json.dumps(self.outcome,indent=1,default=str))
    def _save_trace(self):
        rec={'arm':self.arm,'max_explore_actions':MAX_EXPLORE_ACTIONS,'explore_actions':self.explore_actions,'resets':self.resets,'episode_count':len(self.episodes),'initial_hash':self.episodes[0].initial.hash() if self.episodes else None,'trace':self.trace,'probes':self.probes}
        (TASK_DIR/'exploration_trace.json').write_text(json.dumps(rec,indent=1,default=str))
    # ----- MFP parsing -----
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
    # ----- exploration feedback helpers -----
    def _record_transition(self,action,before,after):
        if after is None: return
        if action.kind=='reset':
            self.episode=Episode(after,[],[after]); self.episodes.append(self.episode); self.resets+=1; self.current_grid=after; self.trace.append({'kind':'reset','before':before.hash() if before else None,'after':after.hash()}); return
        if self.episode is None: self.episode=Episode(before or after,[],[before or after]); self.episodes.append(self.episode)
        if before is None: before=self.episode.observations[-1]
        self.episode.actions.append(action); self.episode.observations.append(after); self.current_grid=after
        self.trace.append({'kind':action.kind,'text':action.text,'row':action.row,'col':action.col,'before':before.hash(),'after':after.hash()})
    def _emit(self,ga,names):
        if ga.kind=='click':
            # clip fixed/probe click to legal public board bounds (same legality handling as frozen A)
            if self.current_grid is not None:
                rr=min(max(ga.row or 0,0),self.current_grid.height-1); cc=min(max(ga.col or 0,0),self.current_grid.width-1)
                ga=GridAction.click(rr,cc)
            txt=ga.to_runner(self.current_grid) if self.current_grid else f'click {ga.col} {ga.row}'
            if not any(n==txt or (n.startswith('click [') and ga.kind=='click') for n in names):
                # choose any legal click range/action if exact not listed (runner accepts range declaration)
                cl=[n for n in names if n.startswith('click')]
                if not cl: self._unknown('no_click_available',{'names':names}); raise Phase40Unknown('no_click_available')
                txt=cl[0] if not txt else txt
        else:
            txt=ga.to_runner(self.current_grid) if self.current_grid else ga.text
        if ga.kind in ('move_left','move_right','move_up','move_down','click','noop','reset') and txt not in names:
            if ga.kind.startswith('move_') and ga.kind[5:] in names: txt=ga.kind[5:]
            elif 'noop' in names and ga.kind!='reset': txt='noop'
            elif ga.kind=='reset' and 'reset' not in names: return None
        self.pending_action=GridAction.from_runner(txt,self.current_grid) if txt!='go-to-test' else GridAction.protocol('go_to_test','go-to-test')
        if self.pending_action.kind=='unknown': self.pending_action=ga
        self._log('interactive_action',internal_kind=ga.kind,row=ga.row,col=ga.col,runner_text=txt,names=names)
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data=txt))
    def _start_probe_if_needed(self,names):
        if self.arm!='C' or 'reset' not in names or len(self.probes)>=MAX_PROBES or self.explore_actions>=MAX_EXPLORE_ACTIONS: return None
        surv,elim=fit_bridge(self.episodes,'C')
        if not surv or not self.episodes: return None
        ch=choose_probe_bridge(self.episodes,surv,self.episodes[0].initial,MAX_EXPLORE_ACTIONS-self.explore_actions,'C')
        if not ch: return None
        if ch['cost']+self.explore_actions>MAX_EXPLORE_ACTIONS: return None
        self.probes.append({'name':ch['name'],'distinct':ch['distinct'],'cost':ch['cost'],'survivors_before':len(surv)})
        self.probe_queue=[GridAction.protocol('reset','reset')]+list(ch['sequence'])
        self._log('probe_selected',name=ch['name'],cost=ch['cost'],distinct=ch['distinct'],survivors_before=len(surv))
        return 'probe'
    # ----- Act -----
    def Act(self,request,context):
        if self._baseline: return self._baseline.Act(request,context)
        text=getattr(request.observation,'text_data','') or ''; acts=list(request.reactive_action_space.available_actions); names=[a.text_data for a in acts]
        # MFP test phase
        mfp_like=('step' in names) or any(n.startswith('choose_option_') for n in names) or ('"video_location"' in text)
        if self.task_name=='mfp' and mfp_like:
            if self.phase!='mfp_test': self.phase='mfp_test'; self.t_enter_test=self.t_enter_test or time.time(); self._save_trace()
            self._parse_mfp_frame(text)
            choices=[n for n in names if n.startswith('choose_option_')]
            if choices: return self._submit(choices,names)
            if 'step' in names:
                self.pending_action=GridAction.protocol('mfp_step','step'); return agent_pb2.ActResponse(action=env_pb2.Action(text_data='step'))
            if 'rewind' in names: return agent_pb2.ActResponse(action=env_pb2.Action(text_data='rewind'))
            self._unknown('unsupported_mfp_actions',{'names':names}); raise Phase40Unknown('unsupported_mfp_actions')
        # Interactive: pending probe actions first
        self.phase='interactive'
        grid=parse_interactive_grid(text)
        if grid is not None: self.current_grid=grid
        if self.current_grid is None: self._unknown('cannot_parse_grid',{'prefix':text[:100]}); raise Phase40Unknown('cannot_parse_grid')
        if self.probe_queue:
            ga=self.probe_queue.pop(0); resp=self._emit(ga,names)
            if resp is None: self.probe_queue=[]
            else: self.explore_actions+=1; return resp
        if self.plan_i<len(FIXED_PREFIX):
            kind,arg=FIXED_PREFIX[self.plan_i]
            if kind=='move': ga=GridAction.move(arg)
            elif kind=='click': ga=GridAction.click(arg[0],arg[1])
            else: ga=GridAction.noop()
            self.plan_i+=1; resp=self._emit(ga,names)
            if resp is None:
                # fallback legal protocol
                if 'noop' in names: resp=self._emit(GridAction.noop(),names)
                elif 'go-to-test' in names: return self._goto(names)
                else: self._unknown('planned_action_illegal',{'names':names}); raise Phase40Unknown('planned_action_illegal')
            self.explore_actions+=1; return resp
        # fixed trace complete: C may probe; B never
        if self.arm=='C':
            r=self._start_probe_if_needed(names)
            if r=='probe':
                ga=self.probe_queue.pop(0); resp=self._emit(ga,names); self.explore_actions+=1; return resp
        return self._goto(names)
    def _goto(self,names):
        self._save_trace()
        if 'go-to-test' not in names:
            self._unknown('go_to_test_unavailable',{'names':names}); raise Phase40Unknown('go_to_test_unavailable')
        self.pending_action=GridAction.protocol('go_to_test','go-to-test'); self.plan_i+=1
        self._log('go_to_test')
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data='go-to-test'))
    # ----- prediction/submission -----
    def _submit(self,choices,names):
        self.t_predict=time.time(); self._save_trace()
        if not self.mfp_frames or self.mfp_choices is None:
            self._unknown('missing_mfp_frames_or_choices',{'frames':len(self.mfp_frames)}); raise Phase40Unknown('missing_mfp')
        initial=self.mfp_frames[0]; final=self.mfp_frames[-1]; actions=self.mfp_actions[:max(0,len(self.mfp_frames)-1)]
        before_fit=0
        if self.arm=='B' and self.task_name=='mfp': pass
        surv,elim=fit_bridge(self.episodes,'C'); before_fit=len(surv)+len(elim)
        after_fit=list(surv); visible_kept=[]; pred_final={}
        for r in after_fit:
            try: sim=simulate_bridge(r,initial,actions,horizon=len(actions))
            except Exception: continue
            if len(sim)!=len(self.mfp_frames): continue
            ok=True
            for t in range(len(self.mfp_frames)):
                if sim[t].height!=self.mfp_frames[t].height or sim[t].width!=self.mfp_frames[t].width: ok=False; break
                for rr in range(sim[t].height):
                    for cc in range(sim[t].width):
                        v=self.mfp_frames[t].cells[rr][cc]
                        if v!=MASKED and sim[t].cells[rr][cc]!=v: ok=False; break
                    if not ok: break
                if not ok: break
            if ok: visible_kept.append(r); pred_final[id(r)]=sim[-1]
        # map masks to choices
        mask=final.masked_positions(); rmin=rmax=cmin=cmax=None
        if mask:
            rmin=min(r for r,c in mask); rmax=max(r for r,c in mask); cmin=min(c for r,c in mask); cmax=max(c for r,c in mask)
        mapping=[]
        for r in visible_kept:
            p=pred_final[id(r)]; matches=[]
            if mask:
                patch=[[p.cells[rr][cc] for cc in range(cmin,cmax+1)] for rr in range(rmin,rmax+1)]
                for i,ch in enumerate(self.mfp_choices):
                    if ch.cells==tuple(tuple(row) for row in patch): matches.append(i)
            else:
                for i,ch in enumerate(self.mfp_choices):
                    if ch.cells==p.cells: matches.append(i)
            if matches: mapping.append((r,matches))
        after_choice=len(mapping); chosen=None; agreement=False; support=[]
        if mapping:
            sets={tuple(m) for _,m in mapping}
            if len(sets)==1 and len(next(iter(sets)))==1:
                chosen=next(iter(sets))[0]; agreement=(len(mapping)>1); support=[r.describe() for r,_ in mapping]
        rec={'task_id':self.config.get('env_name'),'arm':self.arm,'family':'masked_frame_prediction','n_frames':len(self.mfp_frames),'n_actions':len(actions),'typed_actions':[a.to_runner(initial) if a.kind!='unknown' else a.text for a in actions],
             'candidate_counts':{'before_fitting_rules_generated':before_fit,'after_exploration_fitting':len(after_fit),'after_visible_frame_checks':len(visible_kept),'after_choice_mapping':after_choice},
             'survivors':len(after_fit),'eliminations':len(elim),'episodes':len(self.episodes),'explore_actions':self.explore_actions,'resets':self.resets,'probes':self.probes,
             'supporting_candidates':support[:8],'agreement':agreement,'chosen_choice':chosen,'available_choices':names,'recorded_epoch':time.time(),'competing':[{'candidate':r.describe(),'matches':m} for r,m in mapping[:8]]}
        if chosen is not None and f'choose_option_{chosen}' in names:
            rec['status']='SELECTED'; rec['reason']='unique_supported_choice'
            (TASK_DIR/'prediction_record.json').write_text(json.dumps(rec,indent=1,default=str))
            self.submissions+=1; self.t_submit=time.time(); txt=f'choose_option_{chosen}'
            self.outcome.update({'status':'submitted','submission':txt,'reason':'unique_supported_choice','evidence':{'choice':chosen,'agreement':agreement,'candidate_counts':rec['candidate_counts']},'family_gap':None})
            self._write_outcome(); self._log('submission',action=txt,choice=chosen,agreement=agreement,counts=rec['candidate_counts'])
            return agent_pb2.ActResponse(action=env_pb2.Action(text_data=txt))
        reason='empty_pool' if not after_fit else ('no_visible_frame_survivor' if not visible_kept else ('no_choice_match' if not mapping else 'candidate_or_choice_disagreement'))
        rec['status']='UNKNOWN'; rec['reason']=reason
        (TASK_DIR/'prediction_record.json').write_text(json.dumps(rec,indent=1,default=str))
        self._unknown('UNKNOWN_mfp:'+reason,rec); raise Phase40Unknown(reason)
    def _unknown(self,reason,payload):
        self.outcome.update({'status':'UNKNOWN','reason':reason,'evidence':payload,'family_gap':'frozen_bridge_cannot_express_or_predict' if self.arm in ('B','C') else 'previous_grid_learner'})
        self._write_outcome(); self._log('UNRESOLVED',reason=reason)
    # ----- Feedback / End / Close -----
    def Feedback(self,request,context):
        if self._baseline: return self._baseline.Feedback(request,context)
        prev=getattr(request.previous_observation,'text_data','') or ''; cur=getattr(request.current_observation,'text_data','') or ''; reward=float(getattr(request,'reward',0) or 0)
        if self.pending_action is not None and self.phase=='interactive':
            before=parse_interactive_grid(prev) or self.current_grid; after=parse_interactive_grid(cur)
            if after is not None:
                self._record_transition(self.pending_action,before,after)
            self.pending_action=None
        if ('"video_location"' in cur) or ('"choices"' in cur):
            self.phase='mfp_test'; self._parse_mfp_frame(cur)
        if reward!=0 and self.submissions:
            self.score+=reward; self._log('scored_feedback',reward=reward); self.outcome['reward']=reward; self.outcome['scored']=True; self._write_outcome()
        return agent_pb2.FeedbackResponse(acknowledged=True)
    def EndEpisode(self,request,context):
        if self._baseline: return self._baseline.EndEpisode(request,context)
        total=float(getattr(request,'total_reward',0) or 0); self.score=total; self.t_end=time.time()
        self.outcome.update({'reward':total,'scored':True,'episode_success':bool(getattr(request,'success',False)),'num_steps':getattr(request,'num_steps',None),'explore_actions':self.explore_actions,'mfp_steps':len(self.mfp_frames)-1 if self.mfp_frames else 0,'resets':self.resets,'submissions':self.submissions,'elapsed':self.t_end-(self.t_initialize or self.t_end)})
        self._write_outcome(); self._save_trace(); return agent_pb2.EndEpisodeResponse(acknowledged=True)
    def Close(self,request,context):
        if self._baseline: return self._baseline.Close(request,context)
        self._log('agent_close'); return agent_pb2.AgentCloseResponse(success=True)
