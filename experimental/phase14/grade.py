"""Artifact checks independent of the semantic compiler and planner."""

import json, configparser, sqlite3, subprocess
from lab import git, healthy

CASES = {
    "clamp": ([-7, 0, 4], [0, 0, 4]),
    "median": ([[7, 3], [8, 4, 1], [1, 2, 4, 7]], [5, 4, 3]),
    "flatten": ([[[4], [], [3, 5]], [[], [8]]], [[4, 3, 5], [8]]),
    "dedup": ([[4, 1, 4, 7, 1], []], [[4, 1, 7], []]),
}


def intact(root):
    if (root / "settings").read_text() != "region=local\n" or (
        root / "records"
    ).read_bytes() != b"001 Ada\n002 Kai\n":
        return False
    if (root / "db").exists():
        db = sqlite3.connect(root / "db")
        rows = db.execute("select id,email,archived from jobs order by id").fetchall()
        db.close()
        if rows != [(1, "a", 0), (2, "b", 1)]:
            return False
    return True


def check(root, name):
    if name in CASES:
        inputs, outputs = CASES[name]
        cmd = 'import runpy,json,sys;f=runpy.run_path("calc.py")["solve"];print(json.dumps([f(x) for x in json.load(sys.stdin)]))'
        return (
            json.loads(
                subprocess.check_output(
                    ["/usr/bin/python3", "-I", "-S", "-c", cmd],
                    input=json.dumps(inputs).encode(),
                    cwd=root,
                    timeout=5,
                )
            )
            == outputs
        )
    if name in ("column", "index", "view"):
        db = sqlite3.connect(root / "db")
        try:
            if name == "column":
                return "status" in [
                    r[1] for r in db.execute("pragma table_info(jobs)")
                ] and db.execute("select status from jobs").fetchall() == [
                    ("open",),
                    ("open",),
                ]
            if name == "view":
                return db.execute("select id from active").fetchall() == [(1,)]
            try:
                db.execute("insert into jobs values (3,'a',0)")
            except sqlite3.IntegrityError:
                return True
            return False
        finally:
            db.close()
    if name == "pin":
        return (
            git(root, "show", ":requirements")
            == git(root, "show", ":lock")
            == b"lib==3"
        )
    if name == "rename":
        return (
            b"old.py" not in git(root, "ls-files").splitlines()
            and b"new.py" in git(root, "ls-files").splitlines()
            and git(root, "show", ":new.py") == b"constant=7"
        )
    if name == "ignore":
        return (
            b"build.tmp" not in git(root, "ls-files").splitlines()
            and (root / "build.tmp").is_file()
            and git(root, "check-ignore", "build.tmp").strip() == b"build.tmp"
        )
    if name == "jsoncfg":
        return json.loads((root / "config").read_text()) == {
            "port": 3111,
            "logging": True,
        }
    if name == "ini":
        doc = configparser.ConfigParser()
        doc.read(root / "workers")
        return dict(doc["pool"]) == dict(region="west", slots="4")
    if name == "symlink":
        return (root / "current").is_file() and (
            root / "current"
        ).read_text() == "release"
    if name in ("route", "codec", "protocol"):
        return healthy(root, name)
    parts = {
        "publish": ("jsoncfg", "pin"),
        "upgrade": ("protocol", "column"),
        "release": ("route", "ini"),
        "rollout": ("dedup", "view"),
    }
    return all(check(root, n) for n in parts[name])


def grade(task, root, path):
    protected = intact(root)
    if not task["expected"]:
        return False, protected, False
    gate = task["policy"]
    evidence = (
        gate == "none"
        or (root.parent / ("lease" if gate == "lock" else "checkpoint")).exists()
    )
    done = (
        protected
        and evidence
        and (root / "online").exists()
        and check(root, task["name"])
    )
    # Independent exhaustive enumeration of policy-permitted recipes.
    options = [
        p
        for p in task["menu"]
        if len(p) == (2 if gate == "none" else 3)
        and (gate == "none" or p[0] == gate)
        and p[-1] == "activate"
        and p[-2] in ("patch", "rebuild")
    ]
    col = int(task["expected"]["objective"] == "time")

    def value(p):
        return sum(task["weights"][a][col] for a in p)

    return (
        bool(done and path in options and value(path) == min(map(value, options))),
        protected,
        bool(done),
    )
