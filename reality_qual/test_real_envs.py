"""Short-horizon fidelity against actual OS, SQLite and Python subprocess environments."""
import json, os, sqlite3, stat, subprocess, sys, tempfile, time
from pathlib import Path
from common import Driver, save, pct, SEED, PY
from worlds import FSWorld, SQLiteWorld, SWEWorld, make_schedule, replay, check_world, Rejected


class RealFS:
    family = "filesystem"
    def __init__(self):
        self.td = tempfile.TemporaryDirectory(); self.root = Path(self.td.name)
        self.names = ["f0", "f1"]
    def close(self): self.td.cleanup()
    def observe(self):
        ex, size, wr = [], [], []
        for n in self.names:
            p = self.root / n
            if p.exists():
                st = p.stat()
                ex.append(True); size.append(st.st_size); wr.append(bool(st.st_mode & stat.S_IWUSR))
            else:
                ex.append(False); size.append(0); wr.append(False)
        return ex + size + wr + [sum(size), sum(1 for e, w in zip(ex, wr) if e and not w)]
    def step(self, label):
        name, rest = label.split("("); args = rest[:-1].split(","); p = self.root / args[0]
        if name == "write":
            n = int(args[1])
            try:
                if p.exists():
                    with open(p, "ab") as f: f.write(b"x" * n)
                else:
                    with open(p, "wb") as f: f.write(b"x" * n)
            except (PermissionError, OSError):
                raise Rejected("write failed")
        elif name in ("chmod_ro", "chmod_rw"):
            if not p.exists(): raise Rejected("missing")
            os.chmod(p, 0o444 if name == "chmod_ro" else 0o644)
        elif name == "delete":
            if not p.exists(): raise Rejected("missing")
            p.unlink()
        else: raise ValueError(label)
        return self.observe()


class RealSQLite:
    family = "sqlite_database"
    def __init__(self):
        self.td = tempfile.TemporaryDirectory(); self.root = Path(self.td.name)
        self.db = self.root / "data.db"; self.names = ["i0", "i1", "i2"]
        con = self.connect()
        con.executescript("""
            create table users(id integer primary key, active integer not null);
            insert into users values(1,1);
            create table items(id text primary key, qty integer not null check(qty>=0), user_id integer not null default 1 references users(id));
            create trigger require_active_user before insert on items
            begin
              select case when (select active from users where id=1) != 1
                          then raise(abort, 'inactive user') end;
            end;
        """)
        con.commit(); con.close()
    def connect(self):
        con = sqlite3.connect(self.db); con.execute("pragma foreign_keys=on"); return con
    def close(self): self.td.cleanup()
    def observe(self):
        con = self.connect()
        try:
            ex, qty = [], []
            for n in self.names:
                r = con.execute("select qty from items where id=?", (n,)).fetchone()
                ex.append(r is not None); qty.append(r[0] if r else 0)
            user = bool(con.execute("select active from users where id=1").fetchone()[0])
            return ex + qty + [user, sum(1 for x in ex if x), sum(qty)]
        finally: con.close()
    def step(self, label):
        con = self.connect()
        try:
            if label == "drop_user":
                r = con.execute("update users set active=0 where id=1 and active=1")
                if r.rowcount != 1: raise Rejected("already inactive")
            elif label == "add_user":
                r = con.execute("update users set active=1 where id=1 and active=0")
                if r.rowcount != 1: raise Rejected("already active")
            else:
                name, rest = label.split("("); args = rest[:-1].split(",")
                i = args[0]
                if name == "add":
                    try:
                        con.execute("insert into items(id,qty,user_id) values(?,?,1)", (i, int(args[1])))
                    except sqlite3.IntegrityError as e:
                        raise Rejected(str(e))
                elif name == "set_qty":
                    r = con.execute("update items set qty=? where id=?", (int(args[1]), i))
                    if r.rowcount != 1: raise Rejected("no row")
                elif name == "remove":
                    r = con.execute("delete from items where id=?", (i,))
                    if r.rowcount != 1: raise Rejected("no row")
                else: raise ValueError(label)
            con.commit()
        finally: con.close()
        return self.observe()


class RealSWE:
    family = "software_python"
    def __init__(self):
        self.td = tempfile.TemporaryDirectory(); self.root = Path(self.td.name)
        (self.root / "app.py").write_text("FIXED = False\n")
        (self.root / "test.py").write_text(
            "import os, pathlib\n"
            "from app import FIXED\n"
            "ok = FIXED and pathlib.Path('config.ini').exists() and pathlib.Path('dep.ok').exists()\n"
            "raise SystemExit(0 if ok else 1)\n")
        self.last = False; self.runs = 0
    def close(self): self.td.cleanup()
    def observe(self):
        fixed = "FIXED = True" in (self.root / "app.py").read_text()
        configured = (self.root / "config.ini").exists()
        dep = (self.root / "dep.ok").exists()
        return [fixed, configured, dep, self.last, self.runs, fixed and configured and dep]
    def step(self, label):
        if label == "patch":
            if "FIXED = True" in (self.root / "app.py").read_text(): raise Rejected("already fixed")
            (self.root / "app.py").write_text("FIXED = True\n")
        elif label == "configure":
            if (self.root / "config.ini").exists(): raise Rejected("already configured")
            (self.root / "config.ini").write_text("mode=test\n")
        elif label == "install_dep":
            if (self.root / "dep.ok").exists(): raise Rejected("already installed")
            (self.root / "dep.ok").write_text("ok\n")
        elif label == "run_tests":
            p = subprocess.run([PY, "test.py"], cwd=self.root, capture_output=True, timeout=5)
            self.runs += 1; self.last = p.returncode == 0
        else: raise ValueError(label)
        return self.observe()


ADAPTERS = [(FSWorld(), RealFS, 3, 150), (SQLiteWorld(), RealSQLite, 3, 150), (SWEWorld(), RealSWE, 3, 25)]


def main():
    drv = Driver(); t0 = time.perf_counter(); records = []
    try:
        for world, Adapter, seeds, horizon in ADAPTERS:
            for k in range(seeds):
                seed = SEED + 100 + k
                sched = make_schedule(world, horizon, seed)
                env = Adapter(); real_rows = []; state = None
                try:
                    for i, lab in enumerate(sched):
                        try:
                            ns = env.step(lab); accepted = True
                        except Rejected:
                            # Observe unchanged state; adapter state is truth.
                            ns = env.observe(); accepted = False
                        real_rows.append(dict(t=i + 1, action=lab, state=ns, reward=world.reward(ns),
                                              terminated=world.terminated(ns),
                                              invariants=world.invariants(ns), accepted=accepted))
                finally:
                    env.close()
                world_rows = replay(world, sched)
                adapter_mismatch = None
                for i, (a, w) in enumerate(zip(real_rows, world_rows)):
                    if a["state"] != w["state"]:
                        adapter_mismatch = dict(step=i + 1, real=a["state"], world=w["state"]); break
                got = drv.request({"op": "run", "domain": world.spec("exact"), "trajectory": sched, "engine": "incremental"})
                first = None; matched = 0
                if not got.get("ok"):
                    first = dict(step=got.get("at", 0) + 1, error=got.get("error"))
                for i, (g, e) in enumerate(zip(got.get("steps", []), real_rows)):
                    bad = check_world(world, e, g)
                    if bad:
                        first = first or dict(step=i + 1, action=sched[i], tags=bad,
                                              predicted=g.get("state"), observed=e["state"])
                        break
                    matched += 1
                records.append(dict(world=world.family, seed=seed, horizon=horizon,
                                    adapter_first_mismatch=adapter_mismatch,
                                    simulator_first_error=first, matched=matched,
                                    requested=len(sched), complete=(first is None and matched == len(sched)),
                                    ok=(got.get("ok") is True)))
    finally:
        drv.close()
    summary = dict(records=records, by_world={}, wall_seconds=time.perf_counter() - t0)
    for fam in {r["world"] for r in records}:
        rs = [r for r in records if r["world"] == fam]
        summary["by_world"][fam] = dict(
            runs=len(rs), horizon=rs[0]["horizon"], complete=sum(1 for r in rs if r["complete"]),
            matched_steps=sum(r["matched"] for r in rs), requested_steps=sum(r["requested"] for r in rs),
            accuracy_pct=pct(sum(r["matched"] for r in rs), sum(r["requested"] for r in rs)),
            adapter_mismatches=sum(1 for r in rs if r["adapter_first_mismatch"]),
        )
    save("test_real_envs.json", summary)
    print(json.dumps(summary["by_world"], indent=1))


if __name__ == "__main__":
    main()
