"""Phase42 V1 adapter: frozen baseline MFP, learned-model planning search, conservative noop first-mismatch change detector."""
from __future__ import annotations
import json, os, time
from pathlib import Path
from collections import deque
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
from phase37.grid import GridObservation,GridAction,EMPTY,MASKED,UNKNOWN
from phase39.full_adapter import FullAuditAdapterServicer,parse_planning_obs,parse_interactive_grid
from phase40.adapter import Phase40AdapterServicer,Phase40Unknown,TASK_DIR
from phase40.c_bridge import fit_bridge,simulate_bridge
PROJECT_CEILING=100
class Phase42Unknown(Phase40Unknown): pass

def _plan_actions(grid,names,goal,limit_clicks=12):
    acts=[]
    for d in ('left','right','up','down'):
        if d in names: acts.append(GridAction.move(d))
    if 'noop' in names: acts.append(GridAction.noop())
    if any(n.startswith('click') for n in names):
        seen=set(); coords=[]
        for r in range(grid.height):
            for c in range(grid.width):
                if grid.cells[r][c] not in (EMPTY,MASKED) and (grid.cells[r][c]!=goal.cells[r][c] if r<goal.height and c<goal.width else True): coords.append((r,c))
        for r,c in coords[:limit_clicks]:
            acts.append(GridAction.click(r,c)); seen.add((r,c))
    return acts

class Phase42AdapterServicer(Phase40AdapterServicer):
    def __init__(self):
        super().__init__(arm='B'); self.frozen=None; self.cd_policy=os.environ.get('PHASE42_CD_POLICY','v1'); self.plan_cache=None; self.plan_actions_used=0; self.plan_goal=None; self.plan_mask=None; self.plan_last_mis=None; self.plan_stall=0; self.plan_log=[]; self.plan_nodes=0
        self.cd_initial=None; self.cd_obs=[]; self.cd_actions=[]; self.cd_tick=0; self.cd_first_change=None; self.cd_confirmed=None; self.cd_stage='explore'; self.cd_submit_frame=None; self.cd_log=[]; self.cd_changed=False
    def Initialize(self,request,context):
        self.config=dict(request.config); self.task_name=self.config.get('task_name','mfp'); self.t_initialize=time.time()
        if self.task_name=='mfp':
            self.frozen=FullAuditAdapterServicer(); return self.frozen.Initialize(request,context)
        return agent_pb2.AgentInitializeResponse(success=True,agent_id='autumn_phase42_v1')
    def Reset(self,request,context):
        if self.frozen: return self.frozen.Reset(request,context)
        return super().Reset(request,context)
    def _log42(self,event,**kw):
        r={'event':event,'epoch':time.time(),'phase':self.phase,'task_name':self.task_name,'explore_actions':self.explore_actions,'plan_actions':self.plan_actions_used,'cd_tick':self.cd_tick,**kw}
        with (TASK_DIR/'phase42_events.jsonl').open('a') as f: f.write(json.dumps(r,default=str)+'\n')
    # ---- planning ----
    def _init_planning(self,data):
        self.phase='planning_test'; self.plan_goal=GridObservation.from_runner_rows(data['goal']); self.plan_mask=data.get('highlight_mask'); self.plan_actions_used=0; self.plan_last_mis=None; self.plan_stall=0; self.plan_log=[]
        if self.frozen is None:
            try: self.plan_cache=fit_bridge(self.episodes,'C')[0]
            except Exception: self.plan_cache=[]
        self._log42('planning_enter',goal_shape=[self.plan_goal.height,self.plan_goal.width],survivors=len(self.plan_cache or []),mask_cells=sum(sum(1 for x in row if x) for row in (self.plan_mask or [])))
    def _mismatch(self,g):
        if self.plan_mask is None or self.plan_goal is None: return 10**9
        n=0
        for r in range(min(g.height,len(self.plan_mask),self.plan_goal.height)):
            for c in range(min(g.width,len(self.plan_mask[r]),self.plan_goal.width)):
                if self.plan_mask[r][c] and g.cells[r][c]!=self.plan_goal.cells[r][c]: n+=1
        return n
    def _planning_act(self,text,names):
        data=parse_planning_obs(text)
        if data is None: return None
        if self.phase!='planning_test': self._init_planning(data)
        cur=GridObservation.from_runner_rows(data['render']); acts=_plan_actions(cur,names,self.plan_goal)
        mis=self._mismatch(cur)
        if self.plan_last_mis is not None and mis>=self.plan_last_mis: self.plan_stall+=1
        else: self.plan_stall=0
        self.plan_last_mis=mis
        chosen=None; found_depth=None; nodes=0; dups=0; method='none'
        # BFS up to depth3 over first surviving executable rule; execute first step
        if self.plan_cache:
            rule=self.plan_cache[0]; q=deque([(cur,[])]); seen={cur.hash()}; limits=400
            while q and nodes<limits and found_depth is None:
                g,path=q.popleft(); nodes+=1
                if self._mismatch(g)==0 and path:
                    chosen=path[0]; found_depth=len(path); method='model_bfs'; break
                if len(path)>=3: continue
                for a in acts:
                    if len(path)>=2 and a.kind=='noop': continue
                    try: ng=simulate_bridge(rule,g,[a],horizon=1)[-1]
                    except Exception: continue
                    if self._mismatch(ng)>=self._mismatch(g) and len(path)>=1: continue
                    h=ng.hash()
                    if h in seen: dups+=1; continue
                    seen.add(h); q.append((ng,path+[a]))
            self.plan_nodes=nodes
            if chosen is None and mis>0:
                # conservative one-step model improvement
                best=None
                for a in acts:
                    try: ng=simulate_bridge(rule,cur,[a],horizon=1)[-1]; nm=self._mismatch(ng)
                    except Exception: continue
                    if best is None or nm<best[0]: best=(nm,a)
                if best and best[0]<mis: chosen=best[1]; method='model_greedy'
        if chosen is None and mis>0:
            # public heuristic: compare color centroids current vs goal within mask
            bestd=None
            for col in {cur.cells[r][c] for r in range(cur.height) for c in range(cur.width) if cur.cells[r][c] not in (EMPTY,MASKED)} | {self.plan_goal.cells[r][c] for r in range(self.plan_goal.height) for c in range(self.plan_goal.width) if self.plan_goal.cells[r][c] not in (EMPTY,MASKED)}:
                cp=[(r,c) for r in range(cur.height) for c in range(cur.width) if cur.cells[r][c]==col]; gp=[(r,c) for r in range(min(cur.height,self.plan_goal.height)) for c in range(min(cur.width,self.plan_goal.width)) if self.plan_goal.cells[r][c]==col]
                if cp and gp:
                    dr=sum(r for r,c in gp)/len(gp)-sum(r for r,c in cp)/len(cp); dc=sum(c for r,c in gp)/len(gp)-sum(c for r,c in cp)/len(cp)
                    for nm,vec in [('down',(dr,0)),('up',(-dr,0)),('right',(0,dc)),('left',(0,-dc))]:
                        mag=vec[0]+vec[1]
                        if mag>0 and nm in names and (bestd is None or mag>bestd[0]): bestd=(mag,nm)
            if bestd: chosen=GridAction.move(bestd[1]); method='heuristic_centroid'
        if chosen is None or self.plan_stall>=6 or self.plan_actions_used>=min(70,PROJECT_CEILING-10-self.explore_actions):
            if 'quit' in names:
                self.outcome.update({'status':'submitted','submission':'quit','reason':'planning_no_supported_path','family_gap':'planner_no_path','planning_log':self.plan_log}); self._write_outcome(); self.submissions+=1
                self._log42('planning_quit',mismatch=mis)
                return agent_pb2.ActResponse(action=env_pb2.Action(text_data='quit'))
        if chosen is None: chosen=GridAction.noop() if 'noop' in names else GridAction.move('left')
        self.plan_actions_used+=1; self.plan_log.append({'tick':self.plan_actions_used,'action':chosen.text,'mismatch_before':mis,'method':method,'nodes':nodes,'dups':dups,'survivors':len(self.plan_cache or [])})
        txt=chosen.to_runner(cur) if chosen.kind!='click' else f'click {chosen.col} {chosen.row}'
        if txt not in names:
            if chosen.kind.startswith('move_') and chosen.kind[5:] in names: txt=chosen.kind[5:]
            elif 'noop' in names: txt='noop'
            else: txt='quit'
        self._log42('planning_action',action=txt,mismatch_before=mis,method=method,nodes=nodes,dups=dups,plan_actions=self.plan_actions_used)
        (TASK_DIR/'planning_record.json').write_text(json.dumps({'actions':self.plan_log,'nodes':self.plan_nodes,'survivors':len(self.plan_cache or [])},indent=1))
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data=txt))
    # ---- change detection ----
    def _cd_start(self,text,names):
        self.phase='cd_test'; self.cd_initial=parse_interactive_grid(text); self.cd_obs=[self.cd_initial] if self.cd_initial is not None else []; self.cd_actions=[]; self.cd_tick=0; self.cd_first_change=None; self.cd_confirmed=None; self.cd_stage='probe'; self.cd_submit_frame=None; self.cd_log=[]
        try: surv=fit_bridge(self.episodes,'C')[0]
        except Exception: surv=[]
        self.plan_cache=surv
        self._log42('cd_enter',initial=self.cd_initial.hash() if self.cd_initial else None,policy=self.cd_policy,survivors=len(surv))
    def _cd_act(self,text,names):
        if self.phase!='cd_test': self._cd_start(text,names)
        cur=parse_interactive_grid(text)
        if cur is not None:
            if self.cd_initial is None: self.cd_initial=cur; self.cd_obs=[cur]
            elif not self.cd_obs or self.cd_obs[-1].cells!=cur.cells:
                self.cd_obs.append(cur)
        # action space phases
        if any(n.startswith('choose_frame_') for n in names) or 'Submit choice' in names:
            if self.cd_stage!='choose' and self.cd_submit_frame is not None and any(n==f'choose_frame_{self.cd_submit_frame}' for n in names):
                action=f'choose_frame_{self.cd_submit_frame}'; self.cd_stage='choose'
                self._log42('cd_choose_frame',frame=self.cd_submit_frame,first_change=self.cd_first_change,confirmed=self.cd_confirmed)
                return agent_pb2.ActResponse(action=env_pb2.Action(text_data=action))
            if 'Submit choice' in names:
                self._log42('cd_submit',frame=self.cd_submit_frame)
                self.submissions+=1; self.t_submit=time.time(); self.outcome.update({'status':'submitted','submission':'Submit choice','reason':'cd_detected_frame_'+str(self.cd_submit_frame),'family_gap':None,'cd_log':self.cd_log})
                self._write_outcome()
                return agent_pb2.ActResponse(action=env_pb2.Action(text_data='Submit choice'))
            if 'quit' in names: return agent_pb2.ActResponse(action=env_pb2.Action(text_data='quit'))
        if self.cd_policy=='abstain':
            self.outcome.update({'status':'submitted','submission':'quit','reason':'cd_always_abstain','family_gap':'no_change_solver','cd_log':self.cd_log}); self._write_outcome()
            self._log42('cd_quit',policy='abstain')
            return agent_pb2.ActResponse(action=env_pb2.Action(text_data='quit'))
        if 'I found the change!' in names and self.cd_stage=='submit_found':
            self.cd_stage='found_sent'; self._log42('cd_found_change',first_change=self.cd_first_change,confirmed=self.cd_confirmed,submit_frame=self.cd_submit_frame)
            return agent_pb2.ActResponse(action=env_pb2.Action(text_data='I found the change!'))
        # No grid change yet: send noops; detect mismatch post-action in Feedback? evaluate current text against initial now for previous action
        # determine if current grid differs from initial (prior action noop)
        if self.cd_obs and self.cd_initial and self.cd_obs[-1].cells!=self.cd_initial.cells and self.cd_tick>0:
            if self.cd_first_change is None: self.cd_first_change=self.cd_tick; self.cd_log.append({'event':'first_change','tick':self.cd_tick})
            if self.cd_policy=='first_mismatch':
                self.cd_submit_frame=self.cd_first_change; self.cd_confirmed=True; self.cd_stage='submit_found'; self._log42('cd_first_mismatch_submit',tick=self.cd_tick)
            elif self.cd_policy=='v1':
                if self.cd_confirmed is None:
                    self.cd_confirmed=False; self.cd_stage='confirm'; self._log42('cd_first_change_confirm_probe',tick=self.cd_tick)
                    if self.cd_tick>=1:
                        # issue one more noop confirmation
                        if 'noop' in names:
                            self.cd_tick+=1; self.cd_actions.append('noop'); self._log42('cd_confirm_noop',tick=self.cd_tick); return agent_pb2.ActResponse(action=env_pb2.Action(text_data='noop'))
                else:
                    self.cd_confirmed=True; self.cd_submit_frame=self.cd_first_change; self.cd_stage='submit_found'; self._log42('cd_confirmed',tick=self.cd_tick)
            if self.cd_stage=='submit_found' and 'I found the change!' in names:
                self.cd_stage='found_sent'; return agent_pb2.ActResponse(action=env_pb2.Action(text_data='I found the change!'))
            if self.cd_stage=='submit_found':
                # wait noops until action legal
                if 'noop' in names:
                    self.cd_tick+=1; return agent_pb2.ActResponse(action=env_pb2.Action(text_data='noop'))
        # quit if probe budget exhausted
        if self.cd_tick>=15 or 'noop' not in names:
            if 'quit' in names:
                self.outcome.update({'status':'submitted','submission':'quit','reason':'cd_no_change_observed','family_gap':'cd_change_not_observed','cd_log':self.cd_log}); self._write_outcome(); self._log42('cd_quit',tick=self.cd_tick)
                return agent_pb2.ActResponse(action=env_pb2.Action(text_data='quit'))
        self.cd_tick+=1; self.cd_actions.append('noop'); self._log42('cd_noop',tick=self.cd_tick)
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data='noop'))
    def Act(self,request,context):
        if self.frozen: return self.frozen.Act(request,context)
        text=getattr(request.observation,'text_data','') or ''; acts=list(request.reactive_action_space.available_actions); names=[a.text_data for a in acts]
        if self.task_name=='planning' or (self.task_name not in ('cd','change_detection') and parse_planning_obs(text) is not None):
            if self.task_name=='planning' or parse_planning_obs(text) is not None:
                r=self._planning_act(text,names)
                if r is not None: return r
        if self.task_name in ('cd','change_detection') or ('changed version' in text) or ('test phase' in text and '"render"' not in text and '[[' in text) or any(n.startswith('choose_frame_') for n in names) or ('I found the change!' in names) or self.phase=='cd_test':
            if self.task_name in ('cd','change_detection') and self.phase!='cd_test' and ('changed version' in text or 'Here is the initial frame' in text or 'You are now in the test phase' in text):
                return self._cd_act(text,names)
            if self.phase=='cd_test':
                return self._cd_act(text,names)
        return super().Act(request,context)
    def Feedback(self,request,context):
        if self.frozen: return self.frozen.Feedback(request,context)
        prev=getattr(request.previous_observation,'text_data','') or ''; cur=getattr(request.current_observation,'text_data','') or ''; reward=float(getattr(request,'reward',0) or 0)
        if parse_planning_obs(cur) is not None or ('changed version' in cur) or ('Here is the initial frame' in cur):
            if parse_planning_obs(cur) is not None:
                if self.phase!='planning_test': self._init_planning(parse_planning_obs(cur))
            else:
                if self.phase!='cd_test': self._cd_start(cur,[])
                elif parse_interactive_grid(cur) is not None: self.cd_obs.append(parse_interactive_grid(cur))
            self.pending_action=None
        else:
            r=super().Feedback(request,context)
            if self.phase=='cd_test' and parse_interactive_grid(cur) is not None:
                g=parse_interactive_grid(cur)
                if not self.cd_obs or self.cd_obs[-1].cells!=g.cells: self.cd_obs.append(g)
            if reward!=0 and self.submissions:
                self.score+=reward
        if reward!=0:
            self.score=reward; self.outcome['reward']=reward; self.outcome['scored']=True; self._write_outcome()
        return agent_pb2.FeedbackResponse(acknowledged=True)
    def EndEpisode(self,request,context):
        if self.frozen: return self.frozen.EndEpisode(request,context)
        total=float(getattr(request,'total_reward',0) or 0); self.score=total; self.t_end=time.time()
        self.outcome.update({'reward':total,'scored':True,'episode_success':bool(getattr(request,'success',False)),'num_steps':getattr(request,'num_steps',None),'explore_actions':self.explore_actions,'plan_actions':self.plan_actions_used,'cd_tick':self.cd_tick,'submissions':self.submissions,'elapsed':self.t_end-(self.t_initialize or self.t_end)})
        self._write_outcome()
        if self.phase=='planning_test':
            try: (TASK_DIR/'planning_record.json').write_text(json.dumps({'actions':self.plan_log,'nodes':self.plan_nodes,'survivors':len(self.plan_cache or []),'reward':total},indent=1))
            except Exception: pass
        return agent_pb2.EndEpisodeResponse(acknowledged=True)
    def Close(self,request,context):
        if self.frozen: return self.frozen.Close(request,context)
        return agent_pb2.Close(request,context) if False else super().Close(request,context)
