import json,time
from pathlib import Path
from collections import Counter
from phase25.run_phase25 import run_one, summarize, aggregate
from phase25_audit import audit_worlds as A
from phase24.memory import PersistentMechanismMemory
out=[]
t0=time.perf_counter()
for idx,spec in enumerate(A.SPECS):
    for cfg in ['A','B','D','E','I']:
        mem=PersistentMechanismMemory(f'/tmp/p25q_mem_{idx}_{cfg}.json',run_id='audit',write_through=False) if cfg in ('H','I') else None
        r=run_one(spec,cfg,100,2026,idx,timeout=2.5,memory=mem,world_factory=A.make_world)
        out.append(r)
        print(spec['id'],cfg,'gen',int(r['genuine_hidden_discovery']),'comp',int(r['construction_success']),'acc',r['open_loop']['transition_accuracy_pct'],'cov',r['open_loop']['coverage_pct'],'hall',r['open_loop']['silent_hallucination_pct'],'to',r['timed_out'],flush=True)
payload={'schema':'phase25q_fresh_audit_v1','manifest':A.manifest(),'elapsed_seconds':round(time.perf_counter()-t0,2),'records':out,'summaries':summarize(out)}
Path('reports/phase25-fundamental-audit/raw/audit_fresh_results.json').write_text(json.dumps(payload,indent=1,default=str))
print('WROTE',len(out),'elapsed',payload['elapsed_seconds'])
