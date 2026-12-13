"""Bounded checks for the v2 worker. Fixture mutation hooks are test-only."""
import json
import os
from pathlib import Path
import resource
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time

from phase8_allocate import allocate
from phase8_run import BIN, inject, fixture, require, timeout
from phase9_client import case, execute, snapshot, submit, supervise, EXAMPLES

PHASES = ["compile","planning","planned","verified","execute","between","recovery"]


def fault(task, point, trace=False):
    events = []
    def change(w, phase, row):
        when = "execute" if point=="recovery" and not events else point
        if phase!=when or len(events)>=(2 if point=="recovery" else 1):
            return
        before = snapshot(w)
        if w.domain=="git":
            w.git("branch","-f",f"support{len(events)}","HEAD")
        elif w.domain=="fs":
            name = "settings" if (w.root/"settings").exists() else "manifest"
            w.write(name, (w.root/name).read_text())
        elif w.domain=="db":
            inject(w,"db")
        elif w.children:
            inject(w,"exit")
        else:
            w.write("manifest",(w.root/"manifest").read_text())
        require(before!=snapshot(w),"ineffective schedule")
        events.append([phase,w.ops])
    row = execute(task, change if point else None, trace)
    return dict(domain=task["domain"],events=events,seed=task["seed"],**row)


def guarded(job):
    signal.signal(signal.SIGALRM,timeout)
    signal.alarm(45)
    try:
        return fault(*job)
    except Exception as exc:
        return dict(status="UNKNOWN",error=type(exc).__name__,reason=str(exc)[:120])
    finally:
        signal.alarm(0)


def security():
    base = dict(version=2,op="qualify",example="migration")
    for k in ["receipt","action","policy","workspace","command","environment","plan","path","scope"]:
        for value in ["../outside","/tmp","SAFE",{"version":2,"state":"previous"}]:
            yield k+str(value),json.dumps(base | {k:value}).encode()
    for i,raw in enumerate([b"\xff",b"["*1500,b'{"version":2,"version":2,"op":"capabilities"}',
                            b" "*4097,b'{"op":"qualify","example":23,"version":2}']):
        yield str(i),raw


def native():
    spec = dict(name="test",variables=[dict(name="x",type="int")],actions=[dict(name="no",requires=["false"])])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"input"
        for i, change in enumerate([dict(goal="1+"),dict(actions=[dict(name="a",cost=-1)]),
                dict(variables=[dict(name="x",entity="unknown",type="int")]),
                dict(actions=[dict(name="a",command="unsafe")]),dict(variables=spec["variables"]*2),
                dict(goal="("*600+"true"+")"*600),dict(goal="x > 9999999999999999999999999")]):
            path.write_text(json.dumps(spec | change))
            p = subprocess.run([BIN,"compile",path,"--json"],capture_output=True,timeout=5)
            yield "input"+str(i),p.returncode==1
        path.write_text(json.dumps(spec))
        for label in ["no()","missing()","99999"]:
            p = subprocess.run([BIN,"verify",path,"--action",label],capture_output=True,timeout=5)
            yield label,p.returncode==1 or json.loads(p.stdout)["verdict"]=="UNSAFE"
        for name,req in [("negative",dict(cost=[[-1]],capacity=[1])),
                         ("solver",dict(cost=[[1]],capacity=[1],command="bad"))]:
            try:
                allocate(req)
            except ValueError:
                yield name,True
            else:
                yield name,False
        with fixture(case(31,710)) as w:
            external = Path(tmp)/"external"
            external.write_text("keep")
            for link in ("hard","sym"):
                f = w.root/"settings"
                f.unlink()
                if link=="hard":
                    os.link(external,f)
                else:
                    f.symlink_to(external)
                try:
                    snapshot(w)
                except ValueError:
                    yield link,external.read_text()=="keep"
                else:
                    yield link,False
        with fixture(case(11,711)) as w:
            w.expected_db = b"wrong"
            try:
                w.migrate("prepare")
            except ValueError:
                yield "locked-db",not w.observe()["prepared"]
            else:
                yield "locked-db",False


def stress(job):
    code,expected = job
    answer = supervise([sys.executable,"-I","-c",code],seconds=.5 if expected=="TIMEOUT" else 4,
                       cancel=lambda:expected=="CANCELLED")
    return answer | dict(expected=expected,passed=answer["status"]==expected)


def run(section, rows):
    if section=="security":
        rows(section,security(),lambda raw:dict(passed=submit(raw)["status"]=="UNSUPPORTED"))
        rows("native",native(),lambda ok:dict(passed=ok))
    elif section=="stress":
        jobs = [("timeout",("import time;time.sleep(30)","TIMEOUT")),
                ("output",("print('x'*200000)","RESOURCE_EXHAUSTED")),
                ("memory",("try: x=bytearray(800000000)\nexcept MemoryError: exit(75)","RESOURCE_EXHAUSTED")),
                ("storage",("import tempfile,time; d=tempfile.mkdtemp();fs=[open(d+'/'+str(i),'wb').write(b'x'*7000000) for i in range(6)];time.sleep(2)","RESOURCE_EXHAUSTED")),
                ("interrupt",("import os;os.abort()","EXECUTION_FAILURE"))]
        jobs.extend((f"cancel{i}",("import time;time.sleep(10)","CANCELLED")) for i in range(10))
        rows(section,jobs,stress)
    elif section=="isolation":
        def check(i):
            if i==0:
                with fixture(case(1,900)) as w:
                    hook = w.repo/".git/hooks/post-commit"
                    hook.write_text("#!/bin/sh\\ntouch unexpected\\n")
                    hook.chmod(0o700)
                    w.execute("library")
                    return dict(passed=not (w.repo/"unexpected").exists())
            if i==1:
                with fixture(case(11,901)) as w:
                    with w.db() as other:
                        other.execute("begin immediate")
                        try:
                            w.migrate("prepare")
                        except sqlite3.OperationalError:
                            return dict(passed=not w.observe()["prepared"])
                    return dict(passed=False)
            if i==2:
                with fixture(case(11,902)) as w:
                    w.migrate("prepare")
                    try:
                        w.migrate("fail")
                    except sqlite3.IntegrityError:
                        with w.db() as db:
                            return dict(passed=db.execute("select sum(cents) from invoices").fetchone()==
                                        db.execute("select sum(amount) from orders").fetchone())
                    return dict(passed=False)
            if i==3:
                os.environ["SD_TEST_CANARY"] = "synthetic"
                try:
                    code = "import os,json;print(json.dumps(dict(passed='SD_TEST_CANARY' not in os.environ)))"
                    return supervise([sys.executable,"-I","-c",code])
                finally:
                    del os.environ["SD_TEST_CANARY"]
            if i==4:
                with fixture(case(23,904)) as w:
                    try:
                        w.start(0,w.target)
                    except OSError:
                        return dict(passed=not w.children)
                    return dict(passed=False)
            with fixture(case(1,905)) as w:
                before = snapshot(w)
                (w.repo/"unrelated").write_text("test")
                w.git("add","unrelated")
                return dict(passed=before!=snapshot(w))
        rows(section,((str(i),i) for i in range(6)),check)
    elif section=="limits":
        def trial(i):
            if i < 5:
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp)/"pid"
                    code = ("import subprocess,time,pathlib; p=subprocess.Popen(['/bin/sleep','30']); "
                            f"pathlib.Path({str(path)!r}).write_text(str(p.pid)); time.sleep(30)")
                    r = supervise([sys.executable,"-I","-c",code],seconds=3,
                                  cancel=lambda:path.exists() and bool(path.read_text()))
                    pid = int(path.read_text())
                    time.sleep(.05)
                    status = Path(f"/proc/{pid}/stat")
                    running = status.exists() and status.read_text().split()[2]!="Z"
                    return r | dict(live=running,passed=not running and r["status"]=="CANCELLED")
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp)/"model"
                model = dict(name="limit",variables=[dict(name="x",type="int")],
                             actions=[dict(name="inc",effects=[dict(target="x",value="x+1")])],
                             horizon=10,goal="x == 100000")
                options = []
                if i==5:
                    with path.open("wb") as f:
                        f.truncate((128<<20)+1)
                elif i==6:
                    model["actions"][0]["params"] = [dict(name="p"+str(k),type="bool") for k in range(25)]
                elif i==7:
                    model["horizon"] = 10001
                elif i==8:
                    options = ["--budget","1000001"]
                else:
                    model["actions"] = [dict(name=f"move{j}",effects=[dict(target="x",value=f"x+{j}")])
                                        for j in range(300)]
                    options = ["--budget","2"]
                if i!=5:
                    path.write_text(json.dumps(model))
                r = subprocess.run([BIN,"plan",path,*options],capture_output=True,timeout=10)
                ok = r.returncode==1 and (b"limit" in r.stderr or b"ground" in r.stderr)
                if i==9:
                    answer = json.loads(r.stdout)
                    ok = not answer["complete"] and not answer["found"] and answer["termination"]=="budget"
                return dict(passed=ok,exit=r.returncode,stderr=r.stderr.decode()[:180],stdout=r.stdout.decode()[:800])
        rows(section,((str(i),i) for i in range(10)),trial)
    elif section=="drift":
        rows(section,((f"{i}/{point}/{r}",(case(i,920000+i*100+r*7+j),point))
                      for r in range(3) for j,point in enumerate(PHASES) for i in [1,17,31,26,41]),guarded)
    elif section=="fresh":
        tasks = json.loads((Path(__file__).resolve().parents[1]/"reports/phase9/sealed.json").read_text())
        rows(section,((str(i),(t["task"],t["point"])) for i,t in enumerate(tasks)),guarded)
    elif section=="pipeline":
        rows(section,((f"{i}/{j}/{trace}",(case(i,90000+i+j*100),None,trace))
                      for j in range(5) for i in [1,11,31,21,41] for trace in [False,True]),guarded)
    elif section=="soak":
        def once(i):
            key = list(EXAMPLES)[i%5]
            raw = json.dumps(dict(version=2,op="qualify",example=key)).encode()
            answer = submit(raw)
            return answer | dict(example=key, invalid=submit(b"{")["status"],
                handles=len(os.listdir("/proc/self/fd")),rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                remaining=Path(f"/proc/self/task/{os.getpid()}/children").read_text())
        rows(section,((str(i),i) for i in range(30)),once)
