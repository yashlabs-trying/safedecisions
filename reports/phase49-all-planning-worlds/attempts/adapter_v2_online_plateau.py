"""Phase49: online planning-phase rule refit, plateau fallback search, exploratory moves instead of zero-action quit."""
from __future__ import annotations
import json,os,re
from pathlib import Path
from phase44.adapter import Phase44AdapterServicer
from phase39.full_adapter import parse_planning_obs
from phase39.learn import Episode
from phase37.grid import GridObservation,GridAction
from phase40.c_bridge import fit_bridge
from phase45.contact import contact_variants
from phase46.hidden import choose_action,infer_hidden,plausible_hidden,step_state
from phase45.planner import mismatch
from phase45.planner import legal_actions
from phase48.fallback import fallback_plan,fallback_fast_contact
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
TD=Path(os.environ.get('PHASE42_TASK_DIR',os.environ.get('PHASE49_TASK_DIR','/tmp/phase49_task'))); TD.mkdir(parents=True,exist_ok=True)
class Phase49AdapterServicer(Phase44AdapterServicer):
    def __init__(self):
        super().__init__(); self.arm='B'; self.hidden=(); self.prev=None; self.plan_actions_used=0; self.plan_stall=0; self.plan_log=[]; self.plan_goal=None; self.plan_mask=None; self.plan_cache=[]; self.exp_cache=[]; self.plan_prev=None; self.expected=None; self.contradictions=[]; self.plan_initial=None; self.pe_actions=[]; self.pe_obs=[]; self.last_grid=None; self.last_action=None
    def _init_planning(self,data):
        self.phase='planning_test'; self.plan_goal=GridObservation.from_runner_rows(data['goal']); self.plan_mask=data.get('highlight_mask'); self.plan_actions_used=0; self.plan_stall=0; self.plan_log=[]; self.plan_prev=None; self.plan_fb_calls=0; self.hidden=(); self.prev=None
        cur=GridObservation.from_runner_rows(data['render']); self.plan_initial=cur; self.pe_actions=[]; self.pe_obs=[cur]; self.last_grid=cur; self.last_action=None
        try: self.exp_cache=contact_variants(fit_bridge(self.episodes,'C')[0],self.episodes[0].initial if self.episodes else None)
        except Exception: self.exp_cache=[]
        self.plan_cache=list(self.exp_cache)
    def _planning_act(self,text,names):
        data=parse_planning_obs(text)
        if data is None: return None
        if self.phase!='planning_test' or self.plan_goal is None: self._init_planning(data)
        cur=GridObservation.from_runner_rows(data['render'])
        # update online planning episode from last real transition
        if self.last_grid is not None and self.last_action is not None:
            if mismatch(cur,self.plan_goal,self.plan_mask)!=mismatch(self.last_grid,self.plan_goal,self.plan_mask) or cur.cells!=self.last_grid.cells:
                self.pe_actions.append(self.last_action); self.pe_obs.append(cur)
                try:
                    nr=fit_bridge([Episode(self.plan_initial,list(self.pe_actions),list(self.pe_obs))],'C')[0]
                    if nr:
                        merged=[]; seen=set()
                        for r in contact_variants(nr,self.plan_initial)+list(self.exp_cache):
                            if r.describe() not in seen: seen.add(r.describe()); merged.append(r)
                        self.plan_cache=merged
                except Exception: pass
            self.last_grid=cur; self.last_action=None
        if self.expected is not None:
            eg,eh=self.expected
            if eg.cells!=cur.cells: self.contradictions.append({'tick':self.plan_actions_used,'predicted':eg.hash(),'actual':cur.hash()})
            self.expected=None
        if self.prev is not None:
            pg,pa=self.prev; self.hidden=infer_hidden(pg,pa,cur,self.hidden,self.plan_cache or [])
        if not self.hidden:
            alts=plausible_hidden(self.prev[0] if self.prev else cur,cur,self.plan_cache or [])
            if alts: self.hidden=tuple(alts[:1])
        mis=mismatch(cur,self.plan_goal,self.plan_mask)
        if self.plan_prev is not None and mis>=self.plan_prev: self.plan_stall+=1
        else: self.plan_stall=0
        self.plan_prev=mis
        budget=min(70,100-10-self.explore_actions-self.plan_actions_used)
        chosen,info=choose_action('B',cur,self.hidden,self.plan_goal,self.plan_mask,names,self.plan_cache or [],budget)
        force_fb=(chosen is None) and self.plan_fb_calls<6
        if force_fb and budget>0 and mis>0:
            self.plan_fb_calls+=1
            fb,finfo=fallback_fast_contact(cur,self.hidden,self.plan_goal,self.plan_mask,self.plan_cache or [],names)
            if fb is None:
                fb,finfo=fallback_plan(cur,self.hidden,self.plan_goal,self.plan_mask,names,self.plan_cache or [],max_nodes=20000,max_seconds=2.0)
            if fb is not None:
                chosen=fb
                if finfo: info.update(finfo)
                self.expected=None
                for r in self.plan_cache or []:
                    if getattr(r,'contact_overlap',False):
                        try: self.expected=step_state(r,(cur,tuple(self.hidden) if self.hidden else ()),chosen); break
                        except Exception: pass
        if chosen is None and budget>0 and self.plan_actions_used<20:
            acts=[a for a in legal_actions(cur,self.plan_goal,self.plan_mask,names,False) if a.kind.startswith('move_') or a.kind=='noop']
            if acts:
                chosen=acts[(self.plan_actions_used)%len(acts)]; info={'method':'explore_collect','nodes':0,'dups':0,'limit':None,'hidden_before':self.hidden}
        if chosen is None:
            if 'quit' in names:
                self.outcome.update({'status':'submitted','submission':'quit','reason':'planning_no_supported_path','planning_log':self.plan_log,'contradictions':self.contradictions}); self._write_outcome(); self.submissions+=1
                return agent_pb2.ActResponse(action=env_pb2.Action(text_data='quit'))
            chosen=GridAction.noop()
        txt=chosen.to_runner(cur) if chosen.kind!='click' else f'click {chosen.col} {chosen.row}'
        if txt not in names:
            if chosen.kind.startswith('move_') and chosen.kind[5:] in names: txt=chosen.kind[5:]
            elif 'noop' in names: txt='noop'
            elif 'quit' in names: txt='quit'
        self.plan_actions_used+=1; self.prev=(cur,chosen); self.last_action=chosen; self.last_grid=cur
        rec={'tick':self.plan_actions_used,'action':txt,'mismatch_before':mis,'method':info.get('method'),'nodes':info.get('nodes'),'dups':info.get('dups'),'limit':info.get('limit'),'hidden_before':self.hidden,'fallback':info.get('fallback',False),'pool':len(self.plan_cache or []),'online_episodes':len(self.pe_actions)}
        self.plan_log.append(rec); (TD/'planning_record.json').write_text(json.dumps({'actions':self.plan_log,'contradictions':self.contradictions,'survivors':len(self.plan_cache or [])},indent=1,default=str))
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data=txt))
