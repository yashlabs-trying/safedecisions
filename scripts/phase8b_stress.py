"""Disposable CLI checks. No external workspace is accepted."""
import concurrent.futures
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time

from phase8b_audit import RAW
from phase8_run import BIN, require
from phase8b_client import EXAMPLES, submit

def stress():
    results={}
    req={"version":1,"op":"qualify","example":"recovery"}
    results["examples"]=[submit(dict(req,example=name)) for name in EXAMPLES]
    require(all(x["status"]=="VERIFIED_SUCCESS" for x in results["examples"]),"example failure")
    for key in ("receipt","plan","command","cwd","shell","target","action","permission"):
        require(submit(req|{key:"not allowed"})["status"]=="UNSUPPORTED",key)
    results["fabricated_fields_rejected"]=8
    rng=random.Random(312)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"task.json"
        spec={"name":"test","variables":[{"name":"x","type":"int"}],
              "actions":[{"name":"inc","effects":[{"target":"x","value":"x+1"}]}],"goal":"x == 5","horizon":8}
        path.write_text(json.dumps(spec))
        def plan(_):
            return json.loads(subprocess.check_output([BIN,"plan",path],timeout=5))["plan"]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            runs=list(pool.map(plan,range(50)))
        require(all(row==["inc()"]*5 for row in runs),"concurrent planning mismatch")
        results["concurrent_plans"]=len(runs)
        for i in range(100):
            expr="".join(rng.choices("()!+*/🥬z",k=1+i))
            path.write_text(json.dumps(spec|{"goal":"@"+expr if i%2 else "1+🥬"+expr}))
            proc=subprocess.run([BIN,"compile",path],capture_output=True,timeout=5)
            require(proc.returncode==1 and b"panic" not in proc.stderr,"parser failure")
        results["malformed_rejected"]=100
        path.write_text(json.dumps(spec|{"goal":"x == -1"}))
        short=json.loads(subprocess.check_output([BIN,"plan",path,"--budget","0"],timeout=5))
        require(not short["complete"] and not short["found"],"incorrect proof")
        results["zero_budget"]=short["termination"]
        proc=subprocess.Popen([BIN,"plan",path,"--algo","ucs","--horizon","100000","--budget","100000"],
                              stdout=subprocess.DEVNULL)
        try:
            time.sleep(.04)
            proc.terminate()
            results["cancel_exit"]=proc.wait(timeout=2)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2)
    return results


if __name__=="__main__":
    (RAW/"stress.json").write_text(json.dumps(stress(),indent=2))
