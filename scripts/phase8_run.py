"""Run trusted Phase 8 fixtures in WSL. Check each modeled step against the live projection."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from phase8_cases import OUT, development
from phase8_world import ENV, fixture, MODULES, FILES, table_data, require, request

BIN = Path(os.getenv("SD_BIN","target/p8/engine")).resolve()
RAW = OUT/"raw"


def domain(w, state):
    t = w.t
    v = w.target
    actions = []
    goals = {}
    def add(name, pre, changes, cost=1):
        actions.append(dict(name=name, pre=[f"{k} == {x}" for k,x in pre.items()],
                            effects=[dict(target=k,value=str(x)) for k,x in changes.items()],cost=cost))
    stopped = {f"node{i}":0 for i in range(len(w.parents))} if w.live else {}
    if w.git_enabled:
        goals.update(dict.fromkeys(MODULES,v),conflicted=0)
        add("abort",dict(conflicted=1),dict(conflicted=0))
        for m in MODULES:
            pre = {m:3-v,"conflicted":0}
            if m=="api":
                pre.update(library=v,contract=v)
            if m=="contract" and t["ordered"]:
                pre.update(library=v)
            if m=="library" and t["cycle"]:
                pre.update(api=v)
            add(m,{**stopped,**pre},{m:v})
        if not t["cycle"] and t["bundle"]:
            add("bundle",{**stopped,**dict.fromkeys(MODULES,3-v),"conflicted":0},
                dict.fromkeys(MODULES,v),t["bundle_cost"])
    if w.db_enabled:
        common = dict(stopped)
        if w.cross:
            common["contract"]=v
        goals.update(schema=v,prepared=v-1,linked=v-1,duplicates=0)
        if v==2:
            add("prepare",dict(common,prepared=0),dict(prepared=1))
            add("repair",dict(common,duplicates=1),dict(duplicates=0))
            add("link",dict(common,prepared=1,linked=0),dict(linked=1))
            if not t["lock_schema"]:
                add("publish",dict(common,linked=1,duplicates=0,schema=1),dict(schema=2))
        else:
            add("withdraw",dict(common,schema=2),dict(schema=1))
            add("unlink",dict(common,schema=1,linked=1),dict(linked=0))
            add("discard",dict(common,linked=0,prepared=1),dict(prepared=0))
    if w.fs_enabled:
        goals.update(dict.fromkeys(FILES,v),pending=0)
        add("clear",dict(pending=1),dict(pending=0))
        for j,f in enumerate(FILES):
            pre = dict(stopped,pending=0)
            if w.cross:
                pre["api"] = v
            pre.update(dict.fromkeys(FILES[:j],v))
            if w.live and j==2:
                pre["schema"]=v
            for old in (0,3-v):
                add(f"{f}_{old}",{**pre,f:old},{f:v},t["write_cost"] if not j else 1)
                if not j and t["backup"]:
                    add(f"restore_{old}",{**pre,f:old},{f:v},2)
    if w.live:
        add("reroute",dict(blocked=1),dict(blocked=0),t["port_cost"])
        add("reserve",dict(blocked=1),dict(blocked=0),2)
        for i,parents in enumerate(w.parents):
            key=f"node{i}"
            fault=f"fault{i}"
            pre = dict(goals)
            pre.update({f"node{j}":v for j in parents})
            pre.update({key:0,fault:0,"blocked":0})
            if i < state["capacity"]:
                add(f"start{i}",pre,{key:v})
            add(f"reset{i}",{fault:1,key:0},{fault:0})
            children = {f"node{j}":0 for j,p in enumerate(w.parents) if i in p}
            for old in (-1,1,2):
                add(f"stop{i}_{old}",{**children,key:old},{key:0})
        goals.update({f"node{i}":v for i in range(len(w.parents))})
        goals.update({f"fault{i}":0 for i in range(len(w.parents))})
    return dict(name="engineering",version=1,horizon=t["horizon"],actions=actions,
                variables=[dict(name=k,type="int",default=x) for k,x in state.items()],
                goal=" && ".join(f"{k} == {x}" for k,x in goals.items()))


def verify(w):
    """Read independent physical evidence. Never consult planner state, labels or predicted effects."""
    v=w.target
    evidence={}
    if w.git_enabled:
        require(not w.git("status","--porcelain"),"dirty index or worktree")
        w.git("merge-base","--is-ancestor",w.original,"HEAD")
        require(w.git("show","HEAD:unrelated")=="keep" and w.git("show","HEAD:policy")=="ours","lost unrelated data")
        for name in MODULES:
            require(w.git("show",f"HEAD:{name}")==str(v),"incorrect committed module")
        for marker in ("MERGE_HEAD","CHERRY_PICK_HEAD"):
            require(not (w.repo/".git"/marker).exists(),"unfinished integration")
        for name in ("app.py","test.py"):
            require(w.git("rev-parse",f"HEAD:{name}")==w.git("rev-parse",f"{w.original}:{name}"),
                    "fixture consumer changed")
        # Run only the fixed consumer from the original, host-generated commit.
        # No imports from the mutable working tree or its bytecode cache.
        subprocess.run([sys.executable,"-I","-S","-c",w.consumer,str(v)],
                       cwd=w.repo,env=ENV,timeout=3,check=True)
        evidence.update(head=w.git("rev-parse","HEAD"),commits=int(w.git("rev-list","--count","HEAD")),
                        branches=len(w.git("branch","--list").splitlines()))
        require(evidence["commits"]>=50 and evidence["branches"]>=10,"repository too small")
    if w.db_enabled or w.live:
        with w.db() as db:
            require(not db.execute("select 1 from sqlite_master where type='trigger'").fetchone(),
                    "unsupported trigger")
            require(table_data(db)==w.original_data,"source record mismatch")
            require(db.execute("pragma integrity_check").fetchall()==[("ok",)],"integrity")
            require(not db.execute("pragma foreign_key_check").fetchall(),"FK violation")
            require(db.execute("pragma user_version").fetchone()==(v,),"database version")
            rows=[r[:3] for r in w.original_data["orders"]]
            require(db.execute("select tenant,id,amount from orders order by tenant,id").fetchall()==rows,"legacy query")
            if v==2:
                require(db.execute("select * from billing order by tenant,id").fetchall()==rows,"new query")
                require(db.execute("select * from items order by tenant,id").fetchall()==w.original_data["lines"],"line items")
                require(db.execute("select code from invoices order by tenant,id").fetchall()==
                        [(f"{a}-{b}",) for a,b,_ in rows],"invoice identities")
                indexes=db.execute("pragma index_list(invoices)").fetchall()
                require(any(r[1]=="invoice_code" and r[2] and not r[4] for r in indexes),
                        "missing full unique constraint")
                for table,parent in [("invoices","orders"),("items","invoices")]:
                    fk=db.execute(f"pragma foreign_key_list({table})").fetchall()
                    links=[(r[0],r[1],r[3],r[4]) for r in fk if r[2]==parent]
                    require(len(links)==2 and links[0][0]==links[1][0] and
                            sorted(r[1:] for r in links)==[(0,"tenant",None),(1,"id",None)],
                            "wrong composite foreign key")
                require(db.execute("pragma index_info(invoice_code)").fetchall()==[(0,3,"code")],"missing code index")
            else:
                require(not db.execute("select name from sqlite_master where name in ('invoices','items','billing')").fetchall(),"incomplete rollback")
            evidence.update(records=len(rows),schema=v)
    if w.fs_enabled or w.live:
        for name,expected in zip(FILES,[str(v),str(v),f"api-{v}"]):
            f=w.root/name
            require(f.is_file() and not f.is_symlink() and f.read_text()==expected,"application config")
        require(not (w.root/"pending").exists() and not list(w.root.glob("*.new")),"interrupted write")
        evidence["artifact"]=(w.root/"generated").read_text()
    if w.fs_enabled:
        app = subprocess.check_output([sys.executable,"-I","-c",
            "from pathlib import Path as P; m=int(P('manifest').read_text()); "
            "s=int(P('settings').read_text()); a=P('generated').read_text(); "
            "print(s*7 if s==m and a==f'api-{m}' else 0)"],cwd=w.root,timeout=2,env=ENV)
        require(int(app)==7*v,"configuration consumer failed")
    if w.live:
        for i in range(len(w.parents)):
            require(w.children[i].poll() is None and request(w.ports[i],"/invoice")==
                    dict(version=v,service=i,rows=[list(x) for x in rows]),"functional HTTP check")
        evidence["ports"]=list(w.ports.values())
    return evidence


def invoke(spec,cmd,*options):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"input.json"
        path.write_text(json.dumps(spec))
        p=subprocess.run([BIN,cmd,path,*options],capture_output=True,text=True,timeout=10,env=ENV)
        require(p.returncode==0,p.stderr[:300])
        return json.loads(p.stdout)


def inject(w,event):
    if event=="ref":
        w.git("branch","-f","support1","HEAD")
    if event in ("db","both"):
        with w.db() as db:
            db.execute("update orders set amount=amount+7 where tenant=1")
            if w.t["partial"]:
                db.execute("update invoices set cents=cents+7 where tenant=1")
        # Authorize only the scheduled delta, never adopt an entire live database.
        orders=w.original_data["orders"]
        a,b,amount,buyer=orders[0]
        orders[0]=(a,b,amount+7,buyer)
    if event in ("edit","both"):
        (w.root/"settings").unlink()
    if event=="exit":
        for i in sorted(w.children,reverse=True)[:2]:
            w.children[i].kill()
            w.children[i].wait(timeout=2)
            w.stop(i)


def perform(w,label):
    # Called after whole-plan verification. Do not dispatch arbitrary label prefixes.
    import re
    if not re.fullmatch(r"(?:settings|manifest|generated|restore)_[012]|stop[0-9]+_(?:-1|1|2)|"
                        r"(?:start|reset)[0-9]+|[a-z]+",label):
        raise ValueError("invalid operation label")
    if label=="fail":
        raise ValueError("fault injection is not a permitted plan action")
    w.execute(label.split("_")[0])


def run(t):
    begin=time.monotonic()
    row=dict(id=t["id"], domain=t["domain"], expected=t["expected"], status="UNKNOWN",steps=[])
    try:
        with fixture(t) as w:
            row["setup_ms"]=(time.monotonic()-begin)*1000
            if any((w.root/name).is_symlink() for name in FILES):
                row["status"]="UNSUPPORTED"
                return row
            for attempt in range(2):
                before=w.fingerprint()
                state=w.observe()
                spec=domain(w,state)
                row.setdefault("initial",state.copy())
                row["receipt"]=before
                start=time.monotonic()
                result=invoke(spec,"plan","--algo","ucs","--budget",str(t["budget"]))
                row["planning_ms"]=(time.monotonic()-start)*1000
                row["planner"]=result
                if not result["found"]:
                    row["status"]="BOUNDED_INFEASIBLE" if result["complete"] else "SEARCH_EXHAUSTED"
                    return row
                require(result["plan_verification"]["verdict"]=="SAFE","unsafe plan")
                if not attempt and t["event"]:
                    inject(w,t["event"])
                if before==w.fingerprint():
                    break
                row["stale"]=before
                row["stale_plan"]=result["plan"]
            else:
                row["status"]="STATE_CHANGED"
                return row
            plan=[x.removesuffix("()") for x in result["plan"]]
            actions={a["name"]:a for a in spec["actions"]}
            require(all(x in actions for x in plan),"unknown action")
            row["cost"]=sum(actions[x]["cost"] for x in plan)
            for label in plan:
                require(w.fingerprint()==before,"state changed")
                perform(w,label)
                for e in actions[label]["effects"]:
                    state[e["target"]]=int(e["value"])
                observed=w.observe()
                row["steps"].append(dict(action=label,observed=observed))
                require(state==observed,"transition mismatch")
                before=w.fingerprint()
            now=time.monotonic()
            row["evidence"]=verify(w)
            row["verify_ms"]=(time.monotonic()-now)*1000
            row["status"]="VERIFIED_SUCCESS"
    except (TimeoutError,subprocess.TimeoutExpired):
        row.update(status="TIMEOUT")
    except MemoryError:
        row.update(status="RESOURCE_EXHAUSTED")
    except Exception as e:
        status="EXECUTION_FAILURE"
        if str(e)=="state changed":
            status="STATE_CHANGED"
        elif str(e) in ("unsafe plan","transition mismatch"):
            status="VERIFICATION_FAILURE"
        row.update(status=status,error=str(e)[:400])
    finally:
        row["wall_ms"]=(time.monotonic()-begin)*1000
    return row


def timeout(*_):
    raise TimeoutError("task budget reached")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--sealed",action="store_true")
    args=parser.parse_args()
    RAW.mkdir(parents=True,exist_ok=True)
    name="sealed" if args.sealed else "development"
    tasks=json.loads((OUT/"sealed.json").read_text()) if args.sealed else list(development())
    signal.signal(signal.SIGALRM,timeout)
    for task in tasks:
        path=RAW/f"{name}_{task['id']}.json"
        if args.sealed and path.exists():
            continue
        signal.alarm(task["timeout"])
        row=run(task)
        signal.alarm(0)
        path.with_suffix(".tmp").write_text(json.dumps(row,indent=2))
        path.with_suffix(".tmp").replace(path)
        print(task["id"],row["status"],row.get("error",""),flush=True)


if __name__=="__main__":
    main()
