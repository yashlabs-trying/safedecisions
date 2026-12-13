"""Evaluator only. No imports by the learner. All writes are disposable."""
import itertools
import hashlib
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import tempfile

# name, observable integer bounds, documented actions (effect and partial guard),
# behavioral note. One development case and three evaluation cases per group.
DATA = [
("ledger","balance4 frozen1 revision2","debit balance-1;credit balance+1","Debit requires an unfrozen account."),
("seats","booked4 open1 wait2","book booked+1;queue wait+1","Book while open. Queue only at capacity."),
("migration","version3 backup1 dirty1","snapshot backup=1;upgrade version+1;clean dirty=0","Upgrade needs a clean database and a backup."),
("quota","used4 quota3 admin1","insert used+1;delete used-1;expand quota+1","Insert below quota. Expand as administrator."),
("stage","dirty1 indexed1 locked1 branch2","stage indexed=1 dirty=1;unstage indexed=0","Cannot stage under lock."),
("publish","draft1 signed1 live1 locked1","sign signed=1 draft=1;publish live=1;withdraw live=0","Publishing needs signature and draft. Withdrawal blocked under lock."),
("trash","file1 bin1 readonly1 rev2","trash file=0,bin=1 file=1;restore file=1,bin=0 bin=1","Trash is disabled for read-only files. Restore into an empty path."),
("cache","source3 built3 dirty1","build built:source,dirty=0;edit source+1,dirty=1","Build only dirty sources."),
("stock","free4 held3 suspended1","reserve free-1,held+1;release held-1,free+1","Reservation blocked while suspended."),
("warehouse","stock5 held3 vip1","reserve2 stock-2,held+2;buy held-1;restock stock+1","Buying the last unit needs VIP. Restock adds two."),
("transfer","left4 right4 locked1","send left-1,right+1;return right-1,left+1","Only outbound transfers require unlock."),
("rental","units4 leased2 due1","lease units-1,leased+1;expire leased=0;renew due=0","Expire if due. Renewal only during a lease."),
("login","token1 attempts3 locked1","login token=1;retry attempts+1","Login when unlocked."),
("cart","items4 paid1 sent1","add items+1;pay paid=1 items>=1;ship sent=1","Add until paid. Ship after payment."),
("webhook","pending3 ready1 delivered3","deliver pending-1,delivered+1 ready=1;enqueue pending+1","Delivery may fail transiently. Queue reliable."),
("token","ttl4 uses3 revoked1","use uses+1 ttl>=1;tick ttl-1;revoke revoked=1","Use only unrevoked tokens."),
("tabs","tabs4 pinned1 focus1","open tabs+1;close tabs-1","Close allowed unless pinned."),
("form","valid1 consent1 sent1 step2","accept consent=1;submit sent=1 valid=1;next step+1","Submit needs consent too. Advance when valid."),
("editor","changes3 online1 synced1","edit changes+1,synced=0;save changes=0,synced=1","Save online; server may be unavailable."),
("wizard","page4 paid1 errors2","advance page+1;back page-1;pay paid=1","Advance if no errors. Payment at final page."),
("pipeline","built1 tested1 deployed1 retries2","build built=1;test tested=1;deploy deployed=1","Test after build, deploy after test."),
("crew","staff4 active3 certified1","start active+1;finish active-1;hire staff+1","Start below staff level with certification."),
("deadline","day4 deadline4 done1","work done=1;tick day+1","Work before deadline."),
("dispatch","jobs4 capacity3 paused1","run jobs-1,capacity-1;refill capacity+1;pause paused=1","Run when unpaused. Refill always available.")
]
GROUPS=("sqlite","files","inventory","api","browser","schedule")

def public(i,version=1):
    name,cols,ops,note=DATA[i]
    fields={x[:-1]:int(x[-1]) for x in cols.split()}
    actions={}
    for op in ops.split(";"):
        action,effects,*when=op.split()
        actions[action]=dict(effects=effects.split(","),when=when,
            args={"quantity":2} if action=="reserve2" else {})
    return dict(name=name,category=GROUPS[i//4],version=version,fields=fields,
                actions=actions,documentation=note,partial=i in (14,18))

def partition(s):
    pairs=[(tuple(x),a) for x in itertools.product(*(range(n+1) for n in s["fields"].values()))
           for a in s["actions"]]
    by=lambda q:hashlib.sha256(repr((s["name"],q)).encode()).digest()
    pairs.sort(key=by)
    return pairs[len(pairs)//4:],pairs[:len(pairs)//4]

# Privileged reference. Different rules per environment, independent of the learner.
def truth(i,x,a,version=1):
    u,v,w,*t=x
    r=[
      lambda: {"debit":(not v,[-1,0,0]),"credit":(True,[1,0,0])},
      lambda: {"book":(v,[1,0,0]),"queue":(u==4,[0,0,1])},
      lambda: {"snapshot":(True,[0,1-v,0]),"upgrade":(v and not w,[1,0,0]),"clean":(True,[0,0,-w])},
      lambda: {"insert":(u<v,[1,0,0]),"delete":(True,[-1,0,0]),"expand":(w,[0,1,0])},
      lambda: {"stage":(u and not w,[0,1-v,0,0]),"unstage":(True,[0,-v,0,0])},
      lambda: {"sign":(u,[0,1-v,0,0]),"publish":(u and v,[0,0,1-w,0]),"withdraw":(not (t or [0])[0],[0,0,-w,0])},
      lambda: {"trash":(u and not w,[-1,1-v,0,0]),"restore":(v and not u,[1,-1,0,0])},
      lambda: {"build":(w,[0,u-v,-w]),"edit":(True,[1,0,1-w])},
      lambda: {"reserve":(not w,[-1,1,0]),"release":(True,[1,-1,0])},
      lambda: {"reserve2":(True,[-2,2,0]),"buy":(v>1 or w,[0,-1,0]),"restock":(True,[2,0,0])},
      lambda: {"send":(not w if version==1 else bool(w),[-1,1,0]),"return":(True,[1,-1,0])},
      lambda: {"lease":(True,[-1,1,0]),"expire":(w,[0,-v,0]),"renew":(v>0,[0,0,-w])},
      lambda: {"login":(not w,[1-u,0,0]),"retry":(True,[0,1,0])},
      lambda: {"add":(not v,[1,0,0]),"pay":(u>0,[0,1-v,0]),"ship":(v,[0,0,1-w])},
      lambda: {"deliver":(v,[-1,0,1]),"enqueue":(True,[1,0,0])},
      lambda: {"use":(u>0 and not w,[0,1,0]),"tick":(True,[-1,0,0]),"revoke":(True,[0,0,1-w])},
      lambda: {"open":(True,[1,0,0]),"close":(not v,[-1,0,0])},
      lambda: {"accept":(True,[0,1-v,0,0]),"submit":(u and v,[0,0,1-w,0]),"next":(u,[0,0,0,1])},
      lambda: {"edit":(True,[1,0,-w]),"save":(v,[-u,0,1-w])},
      lambda: {"advance":(not w,[1,0,0]),"back":(True,[-1,0,0]),"pay":(u==4,[0,1-v,0])},
      lambda: {"build":(True,[1-u,0,0,0]),"test":(u,[0,1-v,0,0]),"deploy":(v,[0,0,1-w,0])},
      lambda: {"start":(v<u and w,[0,1,0]),"finish":(True,[0,-1,0]),"hire":(True,[1,0,0])},
      lambda: {"work":(u<v,[0,0,1-w]),"tick":(True,[1,0,0])},
      lambda: {"run":(not w,[-1,-1,0]),"refill":(True,[0,1,0]),"pause":(True,[0,0,1-w])}
    ][i]()[a]
    y=tuple(k+d for k,d in zip(x,r[1]))
    caps=[int(s[-1]) for s in DATA[i][1].split()]
    return y if r[0] and all(0<=k<=cap for k,cap in zip(y,caps)) else None

# Explicit SQL preconditions and effects, independent of the manual ceiling.
SQL=[
 {"debit":"a=a-1 WHERE b=0","credit":"a=a+1"},
 {"book":"a=a+1 WHERE b=1","queue":"c=c+1 WHERE a=4"},
 {"snapshot":"b=1","upgrade":"a=a+1 WHERE b=1 AND c=0","clean":"c=0"},
 {"insert":"a=a+1 WHERE a<b","delete":"a=a-1","expand":"b=b+1 WHERE c=1"}]

def probe(i,x,a,rng,version=1):
    if i<4:
        db=sqlite3.connect(":memory:")
        try:
            defs=",".join(f"{k} INTEGER CHECK({k} BETWEEN 0 AND {v})"
                for k,v in zip("abc",public(i)["fields"].values()))
            db.execute("CREATE TABLE t("+defs+")")
            db.execute("INSERT INTO t VALUES (?,?,?)",x)
            if not db.execute("UPDATE t SET "+SQL[i][a]).rowcount:return None
            return db.execute("SELECT * FROM t").fetchone()
        except sqlite3.IntegrityError:return None
        finally:db.close()
    y=truth(i,x,a,version)
    if y is None:return None
    if i in (14,18) and a in ("deliver","save") and rng.random()<(.25 if i==14 else .4):
        return None
    if 4<=i<8:
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            if i==4:
                def git(*args):
                    return subprocess.check_output(["/usr/bin/git","-c","core.hooksPath=/dev/null",*args],
                        cwd=d,timeout=2,env={"PATH":os.defpath,"GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":os.devnull})
                git("init","-q")
                (root/"draft").write_text("x")
                if x[1]:git("add","draft")
                if a=="stage":git("add","draft")
                else:git("rm","-q","--cached","--ignore-unmatch","draft")
                return (x[0],int(bool(git("ls-files"))),*x[2:])
            files=[root/str(j) for j in range(len(x))]
            for f,n in zip(files,x):f.write_text(str(n))
            for f,m,n in zip(files,x,y):
                if m!=n:f.write_text(str(n))
            return tuple(int(f.read_text()) for f in files)
    return y
