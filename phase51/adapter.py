"""Phase51: Phase48 greedy+fallback, substituting local-effect rules only when whole-board exploration fit is empty."""
from __future__ import annotations
from phase48.adapter import Phase48AdapterServicer
from phase44.adapter import Phase44AdapterServicer
from phase39.full_adapter import parse_planning_obs
from phase39.learn import Episode
from phase37.grid import GridObservation
from phase40.c_bridge import fit_bridge
from phase45.contact import contact_variants
from phase51.local import local_fit
from phase46.hidden import choose_action,infer_hidden,plausible_hidden,step_state
from phase48.fallback import fallback_plan,fallback_fast_contact
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
class Phase51AdapterServicer(Phase48AdapterServicer):
    def _init_planning(self,data):
        self.phase='planning_test'; self.plan_goal=GridObservation.from_runner_rows(data['goal']); self.plan_mask=data.get('highlight_mask'); self.plan_actions_used=0; self.plan_stall=0; self.plan_log=[]; self.plan_goal_data=data
        try: exact=contact_variants(fit_bridge(self.episodes,'C')[0],self.episodes[0].initial if self.episodes else None)
        except Exception: exact=[]
        if exact: self.plan_cache=exact; self.local_used=False
        else:
            try: self.plan_cache=local_fit(self.episodes)[0]; self.local_used=True
            except Exception: self.plan_cache=[]; self.local_used=False
        self.hidden=(); self.prev=None
