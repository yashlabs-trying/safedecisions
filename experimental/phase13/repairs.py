"""Secondary execution check for the same choices. Never used for selection."""

import json
import os
import socket
import sqlite3
import subprocess
import tempfile
from pathlib import Path

from common import cost, stamp
from fixtures13 import P


def check(r, task):
    t = stamp()
    d = task["domain"]
    x, h = task["x"], task["limit"]
    n = task["steps"][r["choice"]] if r["choice"] is not None else 0
    if not n or x + n > h:
        return dict(blocked=True, ok=False, **cost(t))
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)

        def git(*args):
            return subprocess.check_output(
                ["/usr/bin/git", "-c", "core.hooksPath=/dev/null", *args],
                cwd=folder,
                env={
                    "PATH": os.defpath,
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": os.devnull,
                },
                timeout=5,
            )

        if d == "git":
            git("init", "-q")
            lock = root / "requirements.txt"
            lock.write_text("core==1\nplugin==1\n")
            git("add", "requirements.txt")
            for v in range(x + 1, x + n + 1):
                lock.write_text(f"core=={v}\nplugin=={v + 1}\n")
                git("add", "requirements.txt")
            ok = (
                git("show", ":requirements.txt").decode()
                == f"core=={h}\nplugin=={h + 1}\n"
            )
        if d == "python":
            file = root / "fix.py"
            file.write_text("def remaining(total): return total\n")
            for v in range(x + 1, x + n + 1):
                file.write_text(f"def remaining(total): return max(0,total-{v})\n")
            runner = 'import runpy,json;f=runpy.run_path("fix.py")["remaining"];print(json.dumps([f(n) for n in range(17)]))'
            actual = json.loads(
                subprocess.check_output(
                    ["/usr/bin/python3", "-I", "-S", "-c", runner],
                    cwd=folder,
                    timeout=5,
                )
            )
            ok = actual == [max(0, z - h) for z in range(17)]
        if d == "sqlite":
            db = sqlite3.connect(root / "app.db")
            db.executescript(
                "create table jobs(id integer primary key); insert into jobs values(7);"
            )
            for v in range(x + 1, x + n + 1):
                db.execute(
                    f"alter table jobs add column v{v} integer not null default {v}"
                )
            db.commit()
            db.close()
            db = sqlite3.connect(root / "app.db")
            ok = [q[1] for q in db.execute("pragma table_info(jobs)")] == ["id"] + [
                f"v{v}" for v in range(x + 1, h + 1)
            ] and db.execute("select * from jobs").fetchone() == (
                7,
                *range(x + 1, h + 1),
            )
            db.close()
        if d == "filesystem":
            for v in range(x + 1, h + 1):
                (root / f"{v}.new").write_text(str(v))
            for v in range(x + 1, x + n + 1):
                (root / f"{v}.new").rename(root / f"{v}.ready")
            ok = not list(root.glob("*.new")) and all(
                (root / f"{v}.ready").read_text() == str(v) for v in range(x + 1, h + 1)
            )
        if d == "config":
            file = root / "settings.json"
            file.write_text(json.dumps(dict(debug=False, workers=0)))
            for v in range(x + 1, x + n + 1):
                doc = json.loads(file.read_text())
                doc["workers"] = v
                file.write_text(json.dumps(doc))
            ok = json.loads(file.read_text()) == dict(debug=False, workers=h)
        if d == "service":
            # Repair a local protocol version mismatch. Require an actual health exchange.
            file = root / "protocol"
            file.write_text(str(x))
            for v in range(x + 1, x + n + 1):
                file.write_text(str(v))
            a, b = socket.socketpair()
            with a, b:
                a.settimeout(2)
                b.settimeout(2)
                a.sendall(b"health " + str(h).encode())
                req = b.recv(64)
                b.sendall(b"200" if req == b"health " + file.read_bytes() else b"409")
                ok = a.recv(3) == b"200"
        if d == "workflow":
            db = sqlite3.connect(root / "log.db")
            db.execute("create table deployed(v integer unique)")
            file = root / "live"
            for v in range(x + 1, x + n + 1):
                pending = root / "pending"
                pending.write_text(json.dumps(dict(revision=v)))
                db.execute("insert into deployed values(?)", (v,))
                db.commit()
                pending.replace(file)
            db.close()
            db = sqlite3.connect(root / "log.db")
            ok = json.loads(file.read_text())["revision"] == h and db.execute(
                "select max(v),count(*) from deployed"
            ).fetchone() == (h, h - x)
            db.close()
    return dict(blocked=False, ok=ok, **cost(t))


if __name__ == "__main__":
    tasks = json.loads((P / "manifest.json").read_text())["tasks"]
    rows = list(map(json.loads, (P / "agents.jsonl").read_text().splitlines()))
    assert len(rows) == 504
    with (P / "repairs.jsonl").open("w") as out:
        for r in rows:
            audit = check(r, tasks[r["i"]])
            print(json.dumps(dict(i=r["i"], arm=r["arm"], **audit)), file=out)
            assert audit["ok"] == r["ok"]
