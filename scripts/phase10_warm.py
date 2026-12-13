"""Reuse a stopped fixture image. Never copy a running service or an open transaction."""
import contextlib
import copy
import json
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
from unittest.mock import patch

import phase8_compare as benchmark
from phase10 import BASE, BIN, RAW, case, require, rows, timeout


def startup():
    def measure(binary):
        start=time.perf_counter()
        r=subprocess.run([binary,"--help"],capture_output=True,timeout=5)
        ms=(time.perf_counter()-start)*1000
        require(r.returncode in (0,2) and (r.stdout or r.stderr),"startup")
        return dict(binary=binary.name,ms=ms,exit=r.returncode,bytes=binary.stat().st_size)
    rows("startup",((f"{rep}/{exe.name}",exe) for rep in range(20)
                    for exe in [BASE,BIN][::1 if rep%2==0 else -1]),measure)


def warm():
    frozen={x["seed"]:x["cost"] for x in map(json.loads,(RAW/"economics.jsonl").read_text().splitlines())}
    for rep in range(5):
        for i in benchmark.CASES:
            seed=78000+rep*100+i
            task=case(i,seed)
            start=time.perf_counter()
            with benchmark.fixture(task) as template:
                require(not template.children and not template.reservation,"live template")
                original=template.fingerprint()
                setup_ms=1000*(time.perf_counter()-start)

                @contextlib.contextmanager
                def reset(t):
                    require(t==template.t,"task changed")
                    with tempfile.TemporaryDirectory() as folder:
                        w=copy.copy(template)
                        w.root=Path(folder)/"image"
                        w.repo=w.root/"repo"
                        w.children={}
                        w.ports={}
                        w.blocker=None
                        try:
                            shutil.copytree(template.root,w.root)
                            if template.blocker:
                                w.occupy()
                            require(w.fingerprint()==original,"reset drift")
                            yield w
                        finally:
                            w.close()

                def trial(mode):
                    signal.alarm(45)
                    try:
                        result=benchmark.compare(task,"A" if mode=="D" else mode)
                        require(result["cost"]==frozen[seed],"cost mismatch")
                        require(template.fingerprint()==original,"template changed")
                        return result|dict(seed=seed,policy=mode,setup_ms=setup_ms)
                    finally:
                        signal.alarm(0)
                with patch.object(benchmark,"fixture",reset):
                    rows("warm",((f"{i}/{rep}/{mode}",mode)
                          for mode in "ABCD"[rep%4:]+"ABCD"[:rep%4]),trial)


if __name__=="__main__":
    signal.signal(signal.SIGALRM,timeout)
    startup()
    warm()
