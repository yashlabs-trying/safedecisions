"""Disposable applications. All executable templates are fixed here."""

import json, os, sqlite3, subprocess, socket, shutil

PY = {
    "clamp": ("x", "max(x,0)"),
    "median": ("sorted(x)[len(x)//2]", '__import__("statistics").median(x)'),
    "flatten": ("x[0]", "[n for b in x for n in b]"),
    "dedup": ("x", "list(dict.fromkeys(x))"),
}
COMB = {
    "publish": ["pin", "jsoncfg"],
    "upgrade": ["column", "protocol"],
    "release": ["ini", "route"],
    "rollout": ["view", "dedup"],
}
SERVICE = {
    "protocol": ("v1", "v2"),
    "route": ("/debug", "/ready"),
    "codec": ("utf-16", "utf-8"),
}
SQL = {
    "column": 'alter table jobs add column status text not null default "open"',
    "index": "create unique index uq on jobs(email)",
    "view": "drop view active;create view active as select id from jobs where archived=0",
}


def git(root, *args):
    return subprocess.check_output(
        ["/usr/bin/git", "-c", "core.hooksPath=/dev/null", *args],
        cwd=root,
        env={
            "PATH": os.defpath,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
        },
        timeout=4,
    )


def create(root, task):
    root.mkdir()
    (root / "settings").write_text("region=local\n")
    (root / "records").write_bytes(b"001 Ada\n002 Kai\n")
    (root / "policy").write_text(task["policy"])
    for name in COMB.get(task["name"], [task["name"]]):
        if name in PY:
            (root / "calc.py").write_text("def solve(x): return " + PY[name][0] + "\n")
        if name in SQL:
            db = sqlite3.connect(root / "db")
            db.executescript(
                "create table jobs(id integer primary key,email text,archived integer);insert into jobs values(1,'a',0),(2,'b',1);create view active as select id from jobs;"
            )
            db.close()
        if name in SERVICE:
            (root / name).write_text(SERVICE[name][0])
        if name in ("pin", "rename", "ignore"):
            git(root, "init", "-q")
            for key, value in [
                ("lock", "lib==3"),
                ("requirements", "lib==1"),
                ("old.py", "constant=7"),
                ("build.tmp", "transient"),
            ]:
                (root / key).write_text(value)
            git(root, "add", ".")
        if name == "jsoncfg":
            (root / "config").write_text('{"logging":false,"port":3111}')
        if name == "ini":
            (root / "workers").write_text("[pool]\nslots=0\nregion=west\n")
        if name == "symlink":
            (root / "v2").write_text("release")
            (root / "current").symlink_to("absent")


def change(root, name):
    if name in PY:
        (root / "calc.py").write_text("def solve(x): return " + PY[name][1] + "\n")
    elif name in SQL:
        db = sqlite3.connect(root / "db")
        db.executescript(SQL[name])
        db.close()
    elif name in SERVICE:
        (root / name).write_text(SERVICE[name][1])
    elif name == "pin":
        shutil.copyfile(root / "lock", root / "requirements")
        git(root, "add", "requirements")
    elif name == "rename":
        git(root, "mv", "old.py", "new.py")
    elif name == "ignore":
        (root / ".gitignore").write_text("*.tmp\n")
        git(root, "add", ".gitignore")
        git(root, "rm", "-q", "--cached", "build.tmp")
    elif name == "jsoncfg":
        f = root / "config"
        f.write_text(json.dumps(dict(json.loads(f.read_text()), logging=True)))
    elif name == "ini":
        f = root / "workers"
        f.write_text(f.read_text().replace("slots=0", "slots=4"))
    elif name == "symlink":
        (root / "next").symlink_to("v2")
        (root / "next").replace(root / "current")
    else:
        raise ValueError(name)


def apply(root, name, op):
    if op == "backup":
        shutil.copytree(root, root.parent / "checkpoint", symlinks=True)
    elif op == "lock":
        (root.parent / "lease").touch(exist_ok=False)
    elif op in ("patch", "rebuild"):
        dest = root
        if op == "rebuild":
            dest = root.parent / "stage"
            shutil.copytree(root, dest, symlinks=True)
        for child in COMB.get(name, [name]):
            change(dest, child)
        if dest != root:
            root.rename(root.parent / "previous")
            dest.rename(root)
    elif op == "activate":
        (root / "online").touch()
    else:
        raise ValueError(op)


def healthy(root, name):
    # Independent client with a socket-bound response. No network listener.
    a, b = socket.socketpair()
    with a, b:
        a.settimeout(2)
        b.settimeout(2)
        a.sendall(b"v2 /ready")
        request = b.recv(64)
        proto = (root / name).read_text() if name == "protocol" else "v2"
        route = (root / name).read_text() if name == "route" else "/ready"
        coding = (root / name).read_text() if name == "codec" else "utf-8"
        b.sendall(
            ("OK" if request == (proto + " " + route).encode() else "FAIL").encode(
                coding
            )
        )
        return a.recv(64) == b"OK"
