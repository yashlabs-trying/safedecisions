"""Frozen compact workloads. Compare bytes and replay witnesses independently."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def write_compact(path,spec):
    """Write a trusted bounded unit assignment in one pass. Rust validates the input."""
    path.write_bytes(json.dumps(spec,separators=(",",":")).encode())


if __name__=="__main__":
    from phase8_scale import build, p
    binary=Path(sys.argv[1]).resolve()
    previous={(x["n"],x["dense"]):x for x in map(json.loads,Path(
        "reports/phase10/raw/final/integration.jsonl").read_text().splitlines()) if x["tag"]=="compact"}
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"input"
        for n,dense in [(500,True),(10000,False)]:
            for rep in range(10):
                for fast in ([False,True] if len(sys.argv)>2 else [False])[::1 if rep%2 else -1]:
                    begin=time.perf_counter_ns()
                    task=build(n,dense)
                    spec=dict(version=1,slots=n,dependencies=list(task["deps"].values()),
                              compatibility="complete" if dense else dict(rows=list(task["allowed"].values())))
                    built=time.perf_counter_ns()
                    if fast:
                        write_compact(path,spec)
                    else:
                        with path.open("w") as f:
                            json.dump(spec,f,separators=(",",":"))
                    encoded=time.perf_counter_ns()
                    assert hashlib.sha256(path.read_bytes()).hexdigest()==previous[n,dense]["sha"]
                    start=time.perf_counter_ns()
                    proc=subprocess.run(["/usr/bin/time","-f","%M",binary,"match",path],
                                        capture_output=True,check=True,timeout=15)
                    end=time.perf_counter_ns()
                    r=json.loads(proc.stdout)
                    assert p.replay(task,r["plan"])[0] and r["plan_verification"]["verdict"]=="SAFE"
                    witness=hashlib.sha256(json.dumps([r["plan"],r["action_ids"]]).encode()).hexdigest()
                    assert witness==previous[n,dense]["witness"]
                    print(json.dumps(dict(n=n,rep=rep,fast=fast,build_ms=(built-begin)/1e6,
                        encode_ms=(encoded-built)/1e6,cli_ms=(end-start)/1e6,total_ms=(end-begin)/1e6,
                        replayed_ms=(time.perf_counter_ns()-begin)/1e6,rss_kib=int(proc.stderr),
                        witness=witness,**r["timings"])),flush=True)
