"""Phase46 hidden-object planning adapter arms B (track+greedy), C (lookahead), D (track+lookahead)."""
from __future__ import annotations
import json,os,re
from pathlib import Path
from phase44.adapter import Phase44AdapterServicer
from phase39.full_adapter import parse_planning_obs
from phase37.grid import GridObservation,GridAction
from phase40.c_bridge import fit_bridge
from phase45.contact import contact_variants
from phase46.hidden import choose_action,infer_hidden,plausible_hidden,step_state
from phase48.fallback import fallback_plan,fallback_fast_contact
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
TD=Path(os.environ.get('PHASE42_TASK_DIR',os.environ.get('PHASE46_TASK_DIR','/tmp/phase46_task'))); TD.mkdir(parents=True,exist_ok=True)
class Phase48AdapterServicer(Phase44AdapterServicer):
    def __init__(self): super().__init__(); self.arm=os.environ.get('PHASE46_ARM','B'); self.hidden=(); self.prev=None; self.plan_actions_used=0; self.plan_stall=0; self.plan_log=[]; self.plan_goal=None; self.plan_mask=None; self.plan_cache=None; self.plan_prev=None; self.fallback_expected=None; self.fallback_contradictions=[]
    def _init_planning(self,data):
        self.phase='planning_test'; self.plan_goal=GridObservation.from_runner_rows(data['goal']); self.plan_mask=data.get('highlight_mask'); self.plan_actions_used=0; self.plan_stall=0; self.plan_log=[]; self.plan_goal_data=data
        try: self.plan_cache=contact_variants(fit_bridge(self.episodes,'C')[0],self.episodes[0].initial if self.episodes else None)
        except Exception: self.plan_cache=[]
        self.hidden=(); self.prev=None
    def _planning_act(self,text,names):
        data=parse_planning_obs(text)
        if data is None: return None
        if self.phase!='planning_test' or self.plan_goal is None: self._init_planning(data)
        cur=GridObservation.from_runner_rows(data['render'])
        if getattr(self,'fallback_expected',None) is not None:
            exp_grid,exp_hidden=self.fallback_expected; actual_cur=cur
            if exp_grid.cells!=actual_cur.cells:
                self.fallback_contradictions.append({'tick':self.plan_actions_used,'predicted_hash':exp_grid.hash(),'actual_hash':actual_cur.hash(),'visible_movement_predicted':exp_grid.cells!=cur.cells})
            self.fallback_expected=None
        if self.prev is not None:
            pg,pa=self.prev
            self.hidden=infer_hidden(pg,pa,cur,self.hidden,self.plan_cache or [])
            if not self.hidden:
                pass
        if self.arm in ('B','D') and not self.hidden:
            alts=plausible_hidden(self.prev[0] if self.prev else cur,cur,self.plan_cache or [])
            if alts: self.hidden=tuple(alts[:1])
        mis=__import__('phase45.planner',fromlist=['mismatch']).mismatch(cur,self.plan_goal,self.plan_mask)
        if self.plan_prev is not None and mis>=self.plan_prev: self.plan_stall+=1
        else: self.plan_stall=0
        self.plan_prev=mis
        budget=min(70,100-10-self.explore_actions-self.plan_actions_used)
        if (self.plan_stall>=20 and self.arm!='D') or budget<=0 or mis==0:
            chosen=None; info={'method':'stall_or_budget','nodes':0,'dups':0,'limit':'stall' if self.plan_stall>=20 else 'budget','hidden_before':self.hidden}
        else:
            chosen,info=choose_action(self.arm,cur,self.hidden,self.plan_goal,self.plan_mask,names,self.plan_cache or [],budget)
        fallback_info=None
        if chosen is None and budget>0 and mis>0:
            chosen,fallback_info=fallback_fast_contact(cur,self.hidden,self.plan_goal,self.plan_mask,self.plan_cache or [],names)
            if chosen is None:
                chosen,fallback_info=fallback_plan(cur,self.hidden,self.plan_goal,self.plan_mask,names,self.plan_cache or [],max_nodes=20000,max_seconds=5.0)
            if fallback_info: info.update(fallback_info)
            if chosen is not None:
                self.fallback_expected=None
                for r in (self.plan_cache or []):
                    if not getattr(r,'contact_overlap',False): continue
                    try:
                        ns=step_state(r,(cur,tuple(self.hidden) if self.hidden else ()),chosen); self.fallback_expected=ns; break
                    except Exception: pass
        if chosen is None:
            if 'quit' in names:
                self.outcome.update({'status':'submitted','submission':'quit','reason':'planning_no_supported_path','planning_log':self.plan_log,'arm':self.arm,'fallback_contradictions':self.fallback_contradictions}); self._write_outcome(); self.submissions+=1
                return agent_pb2.ActResponse(action=env_pb2.Action(text_data='quit'))
            chosen=GridAction.noop()
        txt=chosen.to_runner(cur) if chosen.kind!='click' else f'click {chosen.col} {chosen.row}'
        legal=chosen.kind=='click' and any(re.match(r'^click \[(\d+)-(\d+)\] \[(\d+)-(\d+)\]$',n) and int(m.group(1))<=chosen.col<=int(m.group(2)) and int(m.group(3))<=chosen.row<=int(m.group(4)) for n in names for m in [re.match(r'^click \[(\d+)-(\d+)\] \[(\d+)-(\d+)\]$',n)] if m) or txt in names
        if not legal:
            if chosen.kind.startswith('move_') and chosen.kind[5:] in names: txt=chosen.kind[5:]
            elif 'noop' in names: txt='noop'
            elif 'quit' in names: txt='quit'
        self.plan_actions_used+=1; rec={'tick':self.plan_actions_used,'action':txt,'mismatch_before':mis,'arm':self.arm,'hidden_before':self.hidden,**info}; self.plan_log.append(rec)
        self.prev=(cur,chosen); (TD/'planning_record.json').write_text(json.dumps({'arm':self.arm,'actions':self.plan_log,'survivors':len(self.plan_cache or []),'fallback_contradictions':self.fallback_contradictions},indent=1,default=str))
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data=txt))
