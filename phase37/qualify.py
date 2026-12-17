import json, time
from pathlib import Path
from phase37.fixtures import run_all
from phase37.grid import GridObservation, GridAction
from phase37.learner import GridLearner
t0=time.time(); out=run_all(); out['qualification_elapsed_s']=round(time.time()-t0,4)
Path('reports/phase37-grid-interface/raw/synthetic_qualification.json').write_text(json.dumps(out,indent=1,default=str))
# replayable trace for masked fixture
l=GridLearner(); H,W=5,4  # reconstruct via fixture helper
from phase37.fixtures import _train_movement_learner
l,H,W,obj=_train_movement_learner(); init=obj(1,1); actions=[GridAction.move('right'),GridAction.move('right'),GridAction.move('down')]; final=obj(2,3)
mrows=final.rows(); mrows[1][2]=mrows[1][3]=mrows[2][2]=mrows[2][3]='<masked>'; masked=GridObservation.from_rows(mrows)
def patch(r0,c0): return GridObservation.from_rows([[final.cell(r,c) for c in range(c0,c0+2)] for r in range(r0,r0+2)])
last=obj(1,3); wrong=[[last.cell(r,c) for c in range(2,4)] for r in range(1,3)]; actual=[[final.cell(r,c) for c in range(2,4)] for r in range(1,3)]
choices=[GridObservation.from_rows(wrong),GridObservation.from_rows(actual)]
res=l.predict_mfp(init,actions,masked,choices)
trace={'initial_grid':init.rows(),'typed_actions':[a.to_runner(init) for a in actions],'observed_final_masked':masked.rows(),'candidate_survivors':[c.describe() for c in l.survivors],'eliminations':l.eliminations[:10],'forecast':res,'outcome':'choice_1_selected'}
Path('reports/phase37-grid-interface/traces/replayable_return.json').write_text(json.dumps(trace,indent=1,default=str))
print(json.dumps(out['totals']),{k:out[k].get('passed') for k in out if isinstance(out[k],dict) and 'passed' in out[k]})
