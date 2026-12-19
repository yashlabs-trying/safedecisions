"""Diagnostic probe adapter: legal public interactions on QFSVC planning phase; script via env PHASE45_SCRIPT."""
from __future__ import annotations
import json,os
from pathlib import Path
from phase44.adapter import Phase44AdapterServicer
from phase39.full_adapter import parse_planning_obs
from phase37.grid import GridObservation,GridAction
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
TD=Path(os.environ.get('PHASE45_TASK_DIR','/tmp/phase45_probe')); TD.mkdir(parents=True,exist_ok=True)
class Phase45ProbeAdapter(Phase44AdapterServicer):
    def __init__(self): super().__init__(); self.idx=0; self.script=json.loads(os.environ.get('PHASE45_SCRIPT','[]')); self.frames=[]
    def _planning_act(self,text,names):
        data=parse_planning_obs(text)
        if data is None: return None
        g=GridObservation.from_runner_rows(data['render'])
        self.frames.append({'tick':len(self.frames),'action_next':self.script[self.idx] if self.idx<len(self.script) else 'quit','grid':data['render'],'goal':data['goal'],'mask':data['highlight_mask'],'red':[(r,c) for r in range(g.height) for c in range(g.width) if g.cells[r][c]=='red'],'gold':[(r,c) for r in range(g.height) for c in range(g.width) if g.cells[r][c]=='gold']})
        (TD/'probe_frames.json').write_text(json.dumps(self.frames,indent=1))
        if self.idx<len(self.script):
            at=self.script[self.idx]; self.idx+=1
            if at not in names:
                for cand in (at,):
                    if cand not in names: pass
            return agent_pb2.ActResponse(action=env_pb2.Action(text_data=at))
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data='quit'))
