"""Paired 500-job runs. Use identical generated input and alternate binary order."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from phase8_scale import build, limits, p
from phase8b_audit import RAW


def compare(bins):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        spec=root/"case.json"
        task=build(500,True)
        with spec.open("w") as f:
            json.dump(p.spec_for(task),f,indent=2)
        for label,binary in bins.items():
            shutil.copy(binary,root/label)
        expected=None
        with (RAW/"pair500.jsonl").open("w") as log:
            for i in range(6):
                for label in (list(bins) if i%2==0 else list(reversed(bins))):
                    with (root/"output").open("w+") as out:
                        t=time.perf_counter()
                        proc=subprocess.Popen([root/label,"plan",spec,"--algo","astar","--budget","200000"],
                                              stdout=out,preexec_fn=limits)
                        _,status,ru=os.wait4(proc.pid,0)
                        proc.returncode=os.waitstatus_to_exitcode(status)
                        wall=1000*(time.perf_counter()-t)
                        out.seek(0)
                        answer=json.load(out)
                    if expected is None:
                        expected=answer["action_ids"]
                    assert not status and answer["action_ids"]==expected and p.replay(task,answer["plan"])[0]
                    assert answer["plan_verification"]["verdict"]=="SAFE"
                    row=dict(label=label,rep=i,wall_ms=wall,cpu_ms=1000*(ru.ru_utime+ru.ru_stime),
                             rss_kib=ru.ru_maxrss,plan_ms=answer["elapsed_ms"],timings=answer["timings"],
                             verify_ms=answer["plan_verification"]["stats"]["elapsed_ms"])
                    print(json.dumps(row),file=log,flush=True)
        for label in bins:
            small=root/"small.json"
            small.write_text(json.dumps(p.spec_for(build(50,True)),indent=2))
            exp=root/f"{label}.er"
            subprocess.run(["gprofng","collect","app","-o",exp,"-H","on",root/label,"plan",small],
                           check=True,timeout=90,stdout=subprocess.DEVNULL)
            text=subprocess.check_output(["gprofng","display","text","-limit","35","-metrics",
                "i+heapallocbytes:i+heapalloccnt:name","-sort","i+heapalloccnt","-functions",exp],
                timeout=60,text=True)
            (RAW/f"heap_{label}.txt").write_text(text.rstrip()+"\n")


if __name__=="__main__":
    compare(dict(before=sys.argv[1],after=sys.argv[2]))
