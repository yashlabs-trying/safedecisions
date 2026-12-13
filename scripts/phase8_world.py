"""POSIX benchmark fixtures only. No user paths, external commands or arbitrary patches as inputs."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time

from phase8_service import request

MODULES = ("library", "contract", "api")
FILES = ("settings", "manifest", "generated")
SERVICE = Path(__file__).with_name("phase8_service.py").resolve()
ENV = {"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
       "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "test@example.invalid",
       "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "test@example.invalid",
       "GIT_COMMITTER_DATE": "2020-01-01T00:00:00Z", "GIT_AUTHOR_DATE": "2020-01-01T00:00:00Z"}
TABLES = ("tenants", "teams", "users", "catalog", "products", "orders", "lines", "payments",
          "shipments", "receipts")
SCHEMA = """
create table tenants(id integer primary key, name text unique);
create table teams(id integer primary key, tenant references tenants);
create table users(id integer primary key, team references teams, email text unique);
create table catalog(id integer primary key, tenant references tenants);
create table products(id integer primary key, catalog references catalog, code text unique);
create table orders(tenant references tenants, id integer, amount integer, buyer references users,
                    primary key(tenant,id));
create table lines(tenant,id,product references products, primary key(tenant,id,product),
                   foreign key(tenant,id) references orders);
create table payments(id integer primary key,tenant, oid,foreign key(tenant,oid) references orders);
create table shipments(id integer primary key, payment references payments);
create table receipts(id integer primary key, shipment references shipments);
pragma user_version=1;
"""


def table_data(db):
    return {t: db.execute(f"select * from {t} order by rowid").fetchall() for t in TABLES}


def require(condition, message):
    if not condition:
        raise ValueError(message)


class World:
    def __init__(self, root, task):
        self.root = root
        self.t = task
        self.repo = root/"repo"
        self.target = task["target"]
        self.domain = task["domain"]
        self.cross = self.domain == "cross"
        self.git_enabled = self.cross or self.domain == "git"
        self.db_enabled = self.cross or self.domain == "db" or task["upgrade"]
        self.fs_enabled = self.cross or self.domain == "fs" or task["upgrade"]
        self.live = self.cross or self.domain == "http"
        self.children = {}
        self.ports = {}
        self.blocker = None
        self.reservation = None
        self.parents = task["parents"]
        self.ops = 0
        self.capacity = task["capacity"]

    def git(self, *args, data=None, conflict=False):
        result = subprocess.run(["/usr/bin/git", "-c", "core.hooksPath=/dev/null", *args], cwd=self.repo,
                                env=ENV, input=data, capture_output=True, text=True, timeout=5)
        require(result.returncode == int(conflict), f"git {args} {result.stderr}")
        return result.stdout.strip()

    def make_git(self, old):
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        def commit(ref, i, subject, files, parent=""):
            header = (f"commit refs/heads/{ref}\nmark :{i}\ncommitter Fixture <test@example.invalid> "
                      f"{1600000000+i} +0000\ndata {len(subject)}\n{subject}\n")
            if parent:
                header += f"from :{parent}\n"
            for key,value in files.items():
                header += f"M 100644 inline {key}\ndata {len(value)}\n{value}\n"
            return header+"\n"
        base = {m:str(old) for m in MODULES}
        base.update(policy="base", unrelated="keep", **{"app.py":
            "from pathlib import Path\n"
            "def read(k): return int(Path(k).read_text())\n"
            "def invoice(n): return n * read('library') + read('api')\n",
            "test.py":"from app import read, invoice\nimport sys\nv=int(sys.argv[1])\n"
                      "assert read('api') == read('contract') == read('library') == v\n"
                      "assert invoice(7)==8*v\n"})
        self.consumer = base["app.py"] + "\n" + base["test.py"].replace("from app import read, invoice", "")
        stream = commit("main", 1, "base", base)
        for i in range(2,51):
            stream += commit("main", i, f"history{i}", {"revision":str(i)}, i-1)
        for i,m in enumerate(MODULES):
            stream += commit(m,51+i,"change-"+m,{m:str(self.target)},50)
        stream += commit("bundle",54,"bundle",{m:str(self.target) for m in MODULES},50)
        stream += commit("conflict",55,"conflict",{"policy":"other"},50)
        stream += commit("main",56,"local",{"policy":"ours"},50)
        for i in range(5):
            stream += commit(f"support{i}",57+i,f"support{i}",{"note":str(i)},50)
        self.git("fast-import","--quiet",data=stream)
        self.git("checkout","-f","main")
        self.original = self.git("rev-parse","HEAD")
        for m in self.t["integrated"]:
            self.git("cherry-pick","refs/heads/"+m)
        if self.t["interrupt"]:
            self.git(self.t["interrupt"],"conflict",conflict=True)
            require(self.git("ls-files","-u"),"missing real conflict")

    @contextlib.contextmanager
    def db(self):
        with contextlib.closing(sqlite3.connect(self.root/"app.db",timeout=.5)) as db:
            db.execute("pragma foreign_keys=on")
            with db:
                yield db

    def make_db(self, version):
        with self.db() as db:
            db.executescript(SCHEMA)
            for j in range(1,self.t["tenants"]+1):
                db.execute("insert into tenants values(?,?)",(j,f"org{j}"))
                db.execute("insert into teams values(?,?)",(j,j))
                db.execute("insert into users values(?,?,?)",(j,j,f"user{j}"))
                db.execute("insert into catalog values(?,?)",(j,j))
                db.execute("insert into products values(?,?,?)",(j,j,f"sku{j}"))
                db.execute("insert into orders values(?,1,?,?)",(j,self.t["seed"]+j,j))
                db.execute("insert into lines values(?,1,?)",(j,j))
                db.execute("insert into payments values(?,?,1)",(j,j))
                db.execute("insert into shipments values(?,?)",(j,j))
                db.execute("insert into receipts values(?,?)",(j,j))
            self.original_data = table_data(db)
        if version == 2 or self.t["partial"]:
            self.migrate("prepare")
            if self.t["duplicates"]:
                with self.db() as db:
                    db.execute("update invoices set code='duplicate'")
            if version == 2:
                self.migrate("link")
                self.migrate("publish")
        if self.t["linked"]:
            self.migrate("link")
        if self.t["partial"]:
            try:
                self.migrate("fail")
            except sqlite3.IntegrityError:
                pass
            else:
                raise ValueError("expected migration failure")

    def migrate(self, action):
        with self.db() as db:
            db.execute("begin immediate")
            expected = getattr(self, "expected_db", None)
            if expected is not None:
                require(hashlib.sha256(db.serialize()).digest() == expected, "state changed")
            if action == "prepare":
                db.execute("""create table invoices(tenant,id,cents integer not null,code text,
                           primary key(tenant,id),foreign key(tenant,id) references orders)""")
                db.execute("insert into invoices select tenant,id,amount,tenant||'-'||id from orders")
            elif action == "repair":
                db.execute("update invoices set code=tenant||'-'||id")
            elif action == "link":
                db.execute("""create table items(tenant,id,product references products,
                           primary key(tenant,id,product),foreign key(tenant,id) references invoices)""")
                db.execute("insert into items select * from lines")
            elif action == "unlink":
                db.execute("drop table items")
            elif action == "publish":
                db.execute("create unique index invoice_code on invoices(code)")
                db.execute("create view billing as select tenant,id,cents from invoices")
                db.execute("pragma user_version=2")
            elif action == "withdraw":
                db.execute("drop view billing")
                db.execute("drop index invoice_code")
                db.execute("pragma user_version=1")
            elif action == "discard":
                db.execute("drop table invoices")
            elif action == "fail":
                db.execute("update invoices set cents=0")
                db.execute("insert into invoices select * from invoices")
            else:
                raise ValueError("unknown migration")

    def write(self, name, value):
        require(name in FILES or name == "pending","file policy")
        tmp = self.root/(name+".new")
        with tmp.open("x") as out:
            out.write(str(value))
        tmp.replace(self.root/name)

    def occupy(self):
        self.blocker = socket.socket()
        self.blocker.bind(("127.0.0.1",0))
        self.blocker.listen()
        self.reserved = self.blocker.getsockname()[1]

    def start(self, i, version):
        require(i not in self.children and len(self.children)<self.capacity, "capacity")
        parents = [self.ports[j] for j in self.parents[i]]
        require(all(request(p) for p in parents), "dependency unavailable")
        with (self.reservation if i==0 and self.reservation else socket.socket()) as sock:
            preferred = self.reserved if i==0 and self.blocker and not (self.root/"alternate").exists() else 0
            if not sock.getsockname()[1]:
                sock.bind(("127.0.0.1",preferred))
            if i==0:
                self.reservation=None
            sock.listen()
            self.ports[i] = sock.getsockname()[1]
            fd = sock.fileno()
            self.children[i] = subprocess.Popen([sys.executable,"-I",SERVICE,str(fd),str(version),str(i),
                                                 *map(str,parents)], pass_fds=(fd,),env=ENV,cwd=self.root,
                                                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(150):
            if request(self.ports[i],"/ready"):
                return
            time.sleep(.01)
        self.stop(i)
        raise ValueError("health timeout")

    def stop(self, i):
        proc = self.children.pop(i)
        proc.terminate()
        try:
            proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2)
        del self.ports[i]

    def close(self):
        for i in list(self.children):
            self.stop(i)
        if self.blocker:
            self.blocker.close()
        if self.reservation:
            self.reservation.close()

    def setup(self):
        old = 3-self.target
        if self.git_enabled:
            self.make_git(old)
        if self.db_enabled or self.live:
            self.make_db(old if self.db_enabled else self.target)
        if self.fs_enabled or self.live:
            for j,name in enumerate(FILES):
                v = self.target if not self.fs_enabled or j<self.t["updated"] else old
                self.write(name, f"api-{v}" if j==2 else v)
            if self.t["backup"]:
                (self.root/"previous").write_text(str(self.target))
            if self.t["missing"]:
                (self.root/self.t["missing"]).unlink()
            if self.t["unsupported"]:
                (self.root/"manifest").unlink()
                (self.root/"manifest").symlink_to("settings")
            if self.t["pending"]:
                self.write("pending",old)
        if self.live:
            if self.t["occupied"]:
                self.occupy()
            for i in range(self.t["running"]):
                self.start(i,old if self.db_enabled else self.target)
            if self.t["fault"] is not None:
                (self.root/f"fault{self.t['fault']}").touch()

    def observe(self):
        state = {}
        if self.git_enabled:
            state.update({m:int((self.repo/m).read_text()) for m in MODULES})
            state["conflicted"] = int(any((self.repo/".git"/p).exists() for p in ("MERGE_HEAD","CHERRY_PICK_HEAD")))
        if self.db_enabled:
            with self.db() as db:
                state["schema"] = db.execute("pragma user_version").fetchone()[0]
                state["prepared"] = int(bool(db.execute("pragma table_info(invoices)").fetchall()))
                state["linked"] = int(bool(db.execute("pragma table_info(items)").fetchall()))
                state["duplicates"] = int(bool(state["prepared"] and db.execute(
                    "select code from invoices group by code having count(*)>1").fetchone()))
        if self.fs_enabled:
            for f in FILES:
                path = self.root/f
                state[f] = int(path.read_text().removeprefix("api-")) if path.exists() else 0
            state["pending"] = int((self.root/"pending").exists())
        if self.live:
            state["blocked"] = int(self.blocker is not None and not (self.root/"alternate").exists())
            state["capacity"] = self.capacity
            for i in range(len(self.parents)):
                running = i in self.children and self.children[i].poll() is None
                reply = request(self.ports[i],"/ready") if running else None
                state[f"node{i}"] = reply["version"] if reply else (-1 if running else 0)
                state[f"fault{i}"] = int((self.root/f"fault{i}").exists())
        return state

    def fingerprint(self):
        h = hashlib.sha256(json.dumps(self.observe(),sort_keys=True).encode())
        for f in sorted(self.root.iterdir()):
            if f.is_file():
                h.update(f.name.encode()+b"\0"+hashlib.sha256(f.read_bytes()).digest())
        if self.git_enabled:
            for args in [("show-ref","--head"),("status","--porcelain"),("ls-files","--stage")]:
                h.update(self.git(*args).encode())
            for f in sorted(self.repo.iterdir()):
                if f.is_file():
                    h.update(f.name.encode()+hashlib.sha256(f.read_bytes()).digest())
        h.update(str(self.ports).encode())
        return h.hexdigest()

    def execute(self, name):
        self.ops += 1
        if name=="abort":
            op = "merge" if (self.repo/".git/MERGE_HEAD").exists() else "cherry-pick"
            self.git(op,"--abort")
        elif name in {*MODULES,"bundle"}:
            self.git("cherry-pick","refs/heads/"+name)
        elif name in ("prepare","publish","repair","withdraw","discard","link","unlink","fail"):
            self.migrate(name)
        elif name=="restore":
            self.write("settings",int((self.root/"previous").read_text()))
        elif name=="clear":
            (self.root/"pending").unlink()
        elif name in FILES:
            v = self.target if name=="settings" else int((self.root/"settings").read_text())
            self.write(name,f"api-{v}" if name=="generated" else v)
        elif name=="reserve":
            self.reservation=socket.socket()
            self.reservation.bind(("127.0.0.1",0))
            (self.root/"alternate").write_text(str(self.reservation.getsockname()[1]))
        elif name=="reroute":
            (self.root/"alternate").touch()
        elif name.startswith("start"):
            self.start(int(name[5:]),self.target)
        elif name.startswith("stop"):
            self.stop(int(name[4:]))
        elif name.startswith("reset"):
            (self.root/f"fault{int(name[5:])}").unlink()
        else:
            raise ValueError("unsupported action")


@contextlib.contextmanager
def fixture(task):
    with tempfile.TemporaryDirectory(prefix="sd8-") as tmp:
        world = World(Path(tmp),task)
        try:
            world.setup()
            yield world
        finally:
            world.close()
