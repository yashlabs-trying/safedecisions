"""Cold verified batch accounting with an independent health reward check."""
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

exe=Path(sys.argv[1]).resolve()
model=json.loads(Path("tasks/health_00.json").read_bytes())
def cpu():
    return sum(r.ru_utime+r.ru_stime for r in
               (resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)))

for i in range(20):
    for n in [0,1,4,64][::1 if i%2==0 else -1]:
        c=cpu()
        start=time.perf_counter_ns()
        payload=json.dumps(dict(version=1,domain=model,prefix=[1] if n else [10000],
                                alternatives=[[j%4] for j in range(max(n,1))])).encode()
        out=subprocess.check_output([exe],input=payload,timeout=10)
        result=json.loads(out)
        if n:
            assert result["status"]=="VERIFIED_SUCCESS" and len(result["alternatives"])==n
            for j,a in enumerate(result["alternatives"]):
                assert a["steps"][0]["reward"]==(2 if j%4<2 else 1)
        else:
            assert result["status"]=="UNKNOWN" and "alternatives" not in result
        print(json.dumps(dict(rep=i,n=n,distinct=min(n,4),status=result["status"],
                              wall_ms=(time.perf_counter_ns()-start)/1e6,
                              cpu_ms=(cpu()-c)*1000,bytes=len(out))),flush=True)
