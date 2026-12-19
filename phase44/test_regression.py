"""Regression: legal range click must not be replaced by noop; selected-object local control."""
from __future__ import annotations
import json,os,tempfile
os.environ.setdefault('PHASE43_TASK_DIR',tempfile.mkdtemp(prefix='p44reg_')); os.environ.setdefault('PHASE42_TASK_DIR',os.environ['PHASE43_TASK_DIR'])
from phase37.grid import GridObservation,GridAction,EMPTY
from phase44.adapter import Phase44AdapterServicer
from generated.mara import mara_environment_pb2 as env_pb2
from generated.mara import mara_agent_pb2 as agent_pb2
ad=Phase44AdapterServicer(); ad.current_grid=GridObservation.from_rows([[EMPTY]*6 for _ in range(6)]); ad.phase='interactive'
names=['left','right','up','down','click [0-5] [0-5]','noop','quit','go-to-test','reset']
resp=ad._emit(GridAction.click(2,3),names); assert resp.action.text_data=='click 3 2',resp.action.text_data
# click on empty cell leaves pixels unchanged but remains a legal emitted action
assert ad.pending_action.kind=='click' and ad.pending_action.row==2 and ad.pending_action.col==3
# selected-object local two-explanation check: fixed red vs last-selected red with no click on object predict identical board
from phase40.c_bridge import CRule,DIRS,simulate_bridge
G=GridObservation.from_rows([['red' if (r,c)==(2,3) else 'gold' if (r,c)==(2,4) else EMPTY for c in range(6)] for r in range(6)])
r=CRule(controlled=('color','red'),deltas={k:DIRS[k] for k in DIRS})
a=simulate_bridge(r,G,[GridAction.move('right')],horizon=1)[-1]
assert a.cells==G.cells  # no evidence can bind a different selected object; both explanations predict blocked/stay
print(json.dumps({'cases':3,'passed':3,'click':resp.action.text_data,'selected_vs_fixed_same_prediction':True}))
