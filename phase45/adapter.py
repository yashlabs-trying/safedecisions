"""Phase43 planning diagnostic adapter. Same goal parser/action dispatch/completion as Phase42; modes frozen|greedy|revision."""
from __future__ import annotations
import json,os,time
from pathlib import Path
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
from phase37.grid import GridObservation,GridAction
from phase39.full_adapter import parse_planning_obs
from phase40.c_bridge import fit_bridge
from phase42.adapter import Phase42AdapterServicer,PROJECT_CEILING
from phase44.adapter import Phase44AdapterServicer
from phase45.planner import choose_plan,mismatch
from phase45.contact import predict_step,contact_variants
from phase39.full_adapter import parse_planning_obs
from phase37.grid import GridObservation,GridAction
TASK_DIR=Path(os.environ.get('PHASE42_TASK_DIR',os.environ.get('PHASE43_TASK_DIR','/tmp/phase43_task')))
class Phase45AdapterServicer(Phase44AdapterServicer):
    def __init__(self): super().__init__(); self.mode=os.environ.get('PHASE43_PLAN_MODE','revision'); self.forced_rules=None; self.plan_goal=None; self.plan_mask=None; self.plan_actions_used=0; self.plan_stall=0; self.plan_log=[]; self.plan_nodes=0; self.plan_last_mis=None; self.plan_cache=None
    def _init_planning(self,data):
        self.phase='planning_test'; self.plan_goal=GridObservation.from_runner_rows(data['goal']); self.plan_mask=data.get('highlight_mask'); self.plan_actions_used=0; self.plan_stall=0; self.plan_log=[]; self.plan_last_mis=None
        if self.forced_rules is not None:
            self.plan_cache=[] if hasattr(self.forced_rules,'script') else list(self.forced_rules)
        else:
            try: self.plan_cache=contact_variants(fit_bridge(self.episodes,'C')[0],self.episodes[0].initial if self.episodes else None)
            except Exception: self.plan_cache=[]
        self.plan_prev=None
        self._log42('planning_enter',mode=self.mode,survivors=len(self.plan_cache),initial_mismatch=None)
    def _planning_act(self,text,names):
        data=parse_planning_obs(text)
        if data is None: return None
        if self.phase!='planning_test' or self.plan_goal is None: self._init_planning(data)
        cur=GridObservation.from_runner_rows(data['render']); mis=mismatch(cur,self.plan_goal,self.plan_mask)
        if getattr(self,'plan_prev',None) is not None:
            pg,pa=self.plan_prev
            try:
                self.plan_cache=[r for r in self.plan_cache if predict_step(r,pg,pa).cells==cur.cells]
            except Exception: pass
            self.plan_prev=None
        if self.plan_last_mis is not None and mis>=self.plan_last_mis: self.plan_stall+=1
        else: self.plan_stall=0
        self.plan_last_mis=mis
        budget=min(70,PROJECT_CEILING-10-self.explore_actions-self.plan_actions_used)
        scripted=None
        if self.mode=='scripted' and self.forced_rules is not None and hasattr(self.forced_rules,'script'):
            seq=self.forced_rules.script; scripted=seq[min(self.plan_actions_used,len(seq)-1)] if self.plan_actions_used<len(seq) else None
        stall_limit=6 if self.mode in ('frozen','scripted') else 30
        if scripted is not None:
            chosen=scripted; info={'method':'scripted','initial_mismatch':mis,'best_mismatch':mis,'nodes':0,'dups':0,'limit':None,'first_mismatch':None}
        elif self.plan_stall>=stall_limit or budget<=0:
            chosen=None; info={'method':'stalled_or_budget','initial_mismatch':mis,'best_mismatch':mis,'nodes':0,'dups':0,'limit':'stall' if self.plan_stall>=stall_limit else 'budget','first_mismatch':None}
        else:
            chosen,info=choose_plan(self.mode if self.mode!='scripted' else 'frozen',cur,self.plan_goal,self.plan_mask,names,self.plan_cache,budget)
        if chosen is None:
            if 'quit' in names:
                self.outcome.update({'status':'submitted','submission':'quit','reason':'planning_no_supported_path','family_gap':'planner_no_path','planning_log':self.plan_log,'planning_mode':self.mode}); self._write_outcome(); self.submissions+=1
                self._log42('planning_quit',mode=self.mode,mismatch=mis,budget=budget)
                return agent_pb2.ActResponse(action=env_pb2.Action(text_data='quit'))
            chosen=GridAction.move('left')
        self.plan_actions_used+=1; self.plan_nodes=info.get('nodes',0)
        # log before-action predictions/rankings for legal moves under surviving rules (baseline-or-revised predictions)
        rank=[]
        for a in __import__('phase45.planner',fromlist=['legal_actions']).legal_actions(cur,self.plan_goal,self.plan_mask,names,False)[:6]:
            preds=[predict_step(r,cur,a) for r in self.plan_cache] if self.plan_cache else []
            pm=[mismatch(p,self.plan_goal,self.plan_mask) for p in preds]
            rank.append({'action':a.text,'pred_mismatch':min(pm) if pm else None,'contact_variants':sum(1 for r in self.plan_cache if getattr(r,'contact_overlap',False))})
        self.plan_prev=(cur,chosen)
        rec={'tick':self.plan_actions_used,'action':chosen.text,'action_runner':chosen.to_runner(cur) if chosen.kind!='click' else f'click {chosen.col} {chosen.row}','mismatch_before':mis,'mode':self.mode,'rankings_before':rank,'surviving_rules':len(self.plan_cache or []),**info}
        self.plan_log.append(rec)
        txt=chosen.to_runner(cur) if chosen.kind!='click' else f'click {chosen.col} {chosen.row}'
        click_legal = chosen.kind=='click' and bool(__import__('re').match(r'click \[(\d+)-(\d+)\] \[(\d+)-(\d+)\]', next((n for n in names if n.startswith('click [')),''))) and (lambda m: m and int(m.group(1))<=chosen.col<=int(m.group(2)) and int(m.group(3))<=chosen.row<=int(m.group(4)))(__import__('re').match(r'click \[(\d+)-(\d+)\] \[(\d+)-(\d+)\]', next((n for n in names if n.startswith('click [')),'')))
        if txt not in names and not click_legal:
            if chosen.kind.startswith('move_') and chosen.kind[5:] in names: txt=chosen.kind[5:]
            elif 'noop' in names: txt='noop'
            elif 'quit' in names: txt='quit'
        self._log42('planning_action',mode=self.mode,action=txt,mismatch_before=mis,method=info.get('method'),nodes=info.get('nodes'),limit=info.get('limit'),survivors=len(self.plan_cache or []),budget_left=budget)
        (TASK_DIR/'planning_record.json').write_text(json.dumps({'mode':self.mode,'actions':self.plan_log,'nodes':self.plan_nodes,'survivors':len(self.plan_cache or []),'forced':self.forced_rules is not None},indent=1,default=str))
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data=txt))
