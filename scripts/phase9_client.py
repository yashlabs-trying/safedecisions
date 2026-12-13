"""Version 2 local fixture client. Only submit() is an external boundary."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import tempfile
import time

from phase8b_client import EXAMPLES, unique
from phase8_cases import case
from phase8_run import BIN, domain, fixture, invoke, perform, verify, inject, require
from phase8_world import ENV

CLOCK = time.monotonic


def snapshot(w):
    entries = []
    for f in w.root.rglob("*"):
        info = f.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unsupported file")
        # Git refreshes index stat data on status. ls-files covers logical entries.
        if f != w.repo/".git/index":
            entries.append((str(f),info.st_ino,info.st_size,info.st_mtime_ns))
    processes = tuple((i,p.pid,p.poll()) for i,p in w.children.items())
    return w.fingerprint(), sorted(entries), processes


def execute(task, event=None, trace=False):
    started = CLOCK()
    result = dict(status="UNKNOWN", attempts=0, operations=[], detected=0)
    with fixture(task) as w:
        def checkpoint(phase):
            if event:
                event(w, phase, result)
        for attempt in range(2):
            if attempt:
                result["attempts"] = 1
                recovery = CLOCK()
            try:
                before = snapshot(w)
            except ValueError:
                return result | dict(status="UNSUPPORTED")
            state = w.observe()
            if w.db_enabled:
                with w.db() as db:
                    w.expected_db = hashlib.sha256(db.serialize()).digest()
            checkpoint("recovery" if attempt else "compile")
            spec = domain(w, state)
            checkpoint("planning")
            answer = invoke(spec,"plan","--algo","ucs","--budget",str(task["budget"]))
            checkpoint("planned")
            result.update(algorithm=answer["algorithm"], timings=answer["timings"],
                          planning_ms=answer["elapsed_ms"], expanded=answer["expanded"],
                          transitions=answer["generated"])
            if answer["found"]:
                require(answer["plan_verification"]["verdict"]=="SAFE","verification")
                result["verify_ms"] = answer["plan_verification"]["stats"]["elapsed_ms"]
            checkpoint("verified")
            if not event and not attempt and task["event"]:
                inject(w,task["event"])
            actions = {a["name"]:a for a in spec["actions"]}
            checkpoint("execute")
            try:
                require(snapshot(w)==before,"state changed")
                if not answer["found"]:
                    status = "BOUNDED_INFEASIBLE" if answer["complete"] else "SEARCH_EXHAUSTED"
                    if answer["step_errors"]:
                        status = "UNKNOWN"
                    return result | dict(status=status)
                for label in answer["plan"]:
                    name = label.removesuffix("()")
                    action = actions[name]
                    require(snapshot(w)==before,"state changed")
                    perform(w,name)
                    result["operations"].append(name)
                    for effect in action["effects"]:
                        state[effect["target"]] = int(effect["value"])
                    require(w.observe()==state,"verification")
                    if trace:
                        result.setdefault("trace_ms",[]).append(1000*(CLOCK()-started))
                    if w.db_enabled:
                        with w.db() as db:
                            w.expected_db = hashlib.sha256(db.serialize()).digest()
                    before = snapshot(w)
                    checkpoint("between")
                require(snapshot(w)==before,"state changed")
                result["evidence"] = verify(w)
                require(snapshot(w)==before,"state changed")
                if attempt:
                    result["recovery_ms"] = 1000*(CLOCK()-recovery)
                return result | dict(status="VERIFIED_SUCCESS")
            except ValueError as exc:
                if str(exc)!="state changed":
                    return result | dict(status="VERIFICATION_FAILURE")
                result["detected"] += 1
                # Only host-scheduled deltas are eligible for a retry.
                if not (task["event"] or event) or attempt:
                    return result | dict(status="STATE_CHANGED")
    return result | dict(status="STATE_CHANGED")


def limits():
    for key,value in [(resource.RLIMIT_CPU,15),(resource.RLIMIT_AS,512<<20),
                      (resource.RLIMIT_FSIZE,8<<20),(resource.RLIMIT_NOFILE,128),
                      (resource.RLIMIT_CORE,0)]:
        resource.setrlimit(key,(value,value))


def supervise(argv, seconds=45, cancel=lambda:False):
    start = CLOCK()
    peak = children = space = 0
    status = None
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        root = Path(tmp)
        with tempfile.TemporaryFile(dir=tmp) as output:
            proc = subprocess.Popen(argv,env=dict(ENV,TMPDIR=tmp,SD_BIN=str(BIN)),
                stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.DEVNULL,
                start_new_session=True,preexec_fn=limits,cwd=tmp)
            try:
                while proc.poll() is None:
                    rss = 0
                    queue = [proc.pid]
                    for pid in queue:
                        d = Path(f"/proc/{pid}")
                        try:
                            rss += int((d/"statm").read_text().split()[1])*os.sysconf("SC_PAGE_SIZE")
                            queue.extend(map(int,(d/f"task/{pid}/children").read_text().split()))
                        except (OSError,IndexError):
                            continue
                    peak = max(peak,rss)
                    children = max(children,len(queue)-1)
                    try:
                        space = max(space,sum(f.lstat().st_size for f in root.rglob("*")))
                    except FileNotFoundError:
                        pass
                    if cancel():
                        status = "CANCELLED"
                    elif CLOCK()-start >= seconds:
                        status = "TIMEOUT"
                    elif rss>768<<20 or len(queue)>13 or space>32<<20 or output.tell()>65536:
                        status = "RESOURCE_EXHAUSTED"
                    if status:
                        break
                    time.sleep(.02)
            finally:
                try:
                    os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
            if not status and (output.tell()>65536 or proc.returncode in (-9,-25,75)):
                status = "RESOURCE_EXHAUSTED"
            result = dict(status=status or "EXECUTION_FAILURE")
            if not status and not proc.returncode:
                output.seek(0)
                try:
                    result = json.loads(output.read(65537))
                except ValueError:
                    pass
            return result | dict(version=2,tree_rss_bytes=peak,children=children,temp_bytes=space,
                                 wall_ms=1000*(CLOCK()-start))


def submit(body, cancel=lambda:False):
    reject = dict(version=2,status="UNSUPPORTED")
    if not isinstance(body,bytes) or len(body)>4096:
        return reject
    try:
        req = json.loads(body.decode("utf8"),object_pairs_hook=unique)
    except (ValueError,RecursionError):
        return reject
    if type(req)!=dict or type(req.get("version"))!=int or req["version"]!=2:
        return reject
    if req==dict(version=2,op="capabilities"):
        return dict(version=2,status="VERIFIED_SUCCESS",examples=list(EXAMPLES),operations=["qualify"])
    if set(req)!={"version","op","example"} or req["op"]!="qualify":
        return reject
    name = req["example"]
    if type(name)!=str or name not in EXAMPLES:
        return reject
    return supervise([sys.executable,"-E","-s",Path(__file__).resolve(),name],cancel=cancel)


if __name__=="__main__":
    if len(sys.argv)==2:
        i = EXAMPLES[sys.argv[1]]
        try:
            print(json.dumps(execute(case(i,40000+i))))
        except MemoryError:
            sys.exit(75)
    else:
        print(json.dumps(submit(sys.stdin.buffer.read(4097))))
