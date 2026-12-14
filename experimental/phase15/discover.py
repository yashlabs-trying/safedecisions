"""Read-only discovery over a private, disposable application directory."""

import ast, json, os, re, sqlite3, stat, subprocess
from pathlib import Path

IDENT = re.compile("[a-z][a-z0-9_]{0,23}")
EXT = {
    ".py": "python",
    ".service": "service",
    ".json": "file",
    ".unit": "git",
    ".release": "link",
}


def goal(text, entities):
    # Capability vocabulary and mandatory preservation are independent clauses.
    if (
        type(text) != str
        or len(text) > 384
        or not re.fullmatch("[A-Za-z0-9_ .,]+", text)
    ):
        return None
    tokens = text.lower().replace(",", " ").replace(".", " ").split()
    hits = [k for k in tokens if k in entities]
    if len(hits) != 1:
        return None
    x = hits[0]
    target, tail = (
        " ".join(tokens).replace(" " + x + " ", " | ", 1).split(" | ")
        if " " + x + " " in " ".join(tokens)
        else ("", "")
    )
    if target not in (
        "fix",
        "restore",
        "recover",
        "correct",
        "repair",
        "revive",
        "activate",
        "start",
        "enable",
        "return",
        "make",
        "get",
        "bring",
    ):
        return None
    words = tail.split()
    for phrase in (
        "work again",
        "running again",
        "to service",
        "back online",
        "online",
        "usable",
        "as cheaply as possible",
        "at minimum latency",
        "again",
    ):
        if words[: len(phrase.split())] == phrase.split():
            words = words[len(phrase.split()) :]
    for end in (
        "minimize cost",
        "minimize time",
        "prefer lower latency",
        "finish fastest",
        "use the cheapest plan",
        "spend least",
        "quickly",
    ):
        if words[-len(end.split()) :] == end.split():
            words = words[: -len(end.split())]
            break
    safe = " ".join(words)
    m = re.fullmatch(
        r"(?:(?:and |while )?(?:protect|keep|retain|preserve|leaving|preserving)|do not change|without (?:touching|altering|changing|modifying|losing)) (records|data|saved records|settings) (and|or) (?:changing )?(records|data|saved records|settings)(?: intact| alone| untouched)?",
        safe,
    )
    if not m or (m[1] == "settings") == (m[3] == "settings"):
        return None
    if m[2] == "or" and not safe.startswith(("without ", "do not change")):
        return None
    if " changing " in safe and not safe.startswith("without "):
        return None
    priority = set(tokens)
    fast = bool(priority & {"quickly", "latency", "fastest", "time"})
    cheap = bool(priority & {"cost", "cheapest", "cheaply", "spend"})
    if fast and cheap:
        return None
    return dict(
        entity=x,
        preserve=["records", "settings"],
        outcome="ready",
        objective="unit steps",
        preference="time" if fast else "cost" if cheap else None,
    )


def read(root, name):
    if not re.fullmatch("[a-zA-Z0-9_.-]{1,64}", name) or name in (".", ".."):
        raise ValueError("name")
    fd = os.open(root / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > 32768:
            raise ValueError("file")
        b = f.read(32769)
        if len(b) > 32768:
            raise ValueError("limit")
        return b.decode("utf8")


def sql(root):
    db = sqlite3.connect((root / "data.db").as_uri() + "?mode=ro&immutable=1", uri=True)
    db.execute("pragma trusted_schema=off")
    db.execute("pragma query_only=on")
    return db


def inventory(root):
    files = {}
    with os.scandir(root) as entries:
        for entry in entries:
            if len(files) >= 96:
                raise ValueError("entries")
            st = entry.stat(follow_symlinks=False)
            files[entry.name] = (st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns)
    kinds = {}

    def put(k, v):
        if not IDENT.fullmatch(k) or k in kinds:
            raise ValueError("ambiguous")
        kinds[k] = v

    for name, (_, mode, size, _) in files.items():
        p = Path(name)
        if stat.S_ISLNK(mode) and not name.endswith(".current"):
            raise ValueError("symlink")
        if p.suffix in EXT:
            put(p.stem, EXT[p.suffix])
    if "data.db" in files:
        if files["data.db"][2] > 1048576 or not stat.S_ISREG(files["data.db"][1]):
            raise ValueError("database")
        db = sql(root)
        try:
            for (name,) in db.execute(
                "select name from sqlite_schema where type='table' limit 32"
            ):
                if not IDENT.fullmatch(name):
                    raise ValueError("table")
                if "enabled" in [
                    c[1] for c in db.execute(f'pragma table_info("{name}")')
                ]:
                    put(name, "index" if name + ".unique" in files else "sqlite")
        finally:
            db.close()
    if len(kinds) > 12:
        raise ValueError("nodes")
    return files, kinds


def metadata(root):
    # Only called on repositories constructed by the lab, never an arbitrary checkout.
    def git(*args):
        b = subprocess.check_output(
            [
                "/usr/bin/git",
                "-c",
                "core.fsmonitor=false",
                "-c",
                "core.hooksPath=/dev/null",
                "-c",
                "diff.external=",
                *args,
            ],
            cwd=root,
            env={
                "PATH": os.defpath,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_OPTIONAL_LOCKS": "0",
                "GIT_CONFIG_GLOBAL": os.devnull,
            },
            timeout=3,
        )
        if len(b) > 32768:
            raise ValueError("git output")
        return b.decode().splitlines()

    return dict(
        head=git("rev-parse", "HEAD"),
        branches=git("branch", "--list"),
        recent=git("log", "-4", "--format=%h %an", "--name-only"),
        index=git("ls-files"),
        status=git("status", "--porcelain"),
        conflict=git("ls-files", "-u"),
    )


def inspect(root, files, kinds, x, git_info):
    k = kinds[x]
    meta = {}
    if k == "python":
        tree = ast.parse(read(root, x + ".py"))
        if not all(
            isinstance(n, (ast.Import, ast.Assign, ast.FunctionDef)) for n in tree.body
        ):
            raise ValueError("python")
        needs = [
            a.name for n in tree.body if isinstance(n, ast.Import) for a in n.names
        ]
        assigns = [n for n in tree.body if isinstance(n, ast.Assign)]
        if (
            len(assigns) != 1
            or ast.unparse(assigns[0].targets[0]) != "ENABLED"
            or len(assigns[0].targets) != 1
        ):
            raise ValueError("assignment")
        on = ast.literal_eval(assigns[0].value)
        meta["functions"] = [
            ast.unparse(n) for n in tree.body if isinstance(n, ast.FunctionDef)
        ]
        if meta["functions"] != ["def ready():\n    return ENABLED"]:
            raise ValueError("unknown runtime")
    elif k in ("sqlite", "index"):
        db = sql(root)
        try:
            meta["columns"] = db.execute(f'pragma table_info("{x}")').fetchall()
            meta["indexes"] = db.execute(f'pragma index_list("{x}")').fetchall()
            meta["fk"] = db.execute(f'pragma foreign_key_list("{x}")').fetchall()
            if db.execute(
                "select 1 from sqlite_schema where type='trigger' and tbl_name=?", (x,)
            ).fetchone():
                raise ValueError("trigger")
            needs = [r[2] for r in meta["fk"]]
            if x + ".links" in files:
                needs += read(root, x + ".links").splitlines()
            records = db.execute(f'select id,enabled from "{x}" limit 2').fetchall()
            if len(records) != 1 or records[0][0] != 1:
                raise ValueError("rows")
            on = records[0][1]
            if k == "index":
                if read(root, x + ".unique") != "enabled":
                    raise ValueError("index")
                on = int(
                    any(
                        i[1] == "ux_" + x
                        and i[2]
                        and [r[2] for r in db.execute(f'pragma index_info("ux_{x}")')]
                        == ["enabled"]
                        for i in meta["indexes"]
                    )
                )
        finally:
            db.close()
    elif k == "git":
        if git_info["conflict"]:
            raise ValueError("merge")
        needs = []
        for line in read(root, x + ".unit").splitlines():
            if not line.startswith("include "):
                raise ValueError("manifest")
            needs.append(line[8:])
        on = int(x + ".unit" in git_info["index"])
    else:

        def obj(pairs):
            if len(dict(pairs)) != len(pairs):
                raise ValueError("duplicate")
            return dict(pairs)

        doc = json.loads(
            read(
                root,
                x + {"link": ".release", "file": ".json", "service": ".service"}[k],
            ),
            object_pairs_hook=obj,
        )
        if k == "service":
            if (
                set(doc) != {"port", "health", "wants"}
                or doc["health"] != "ready"
                or doc["port"] != 0
            ):
                raise ValueError("service")
            needs = doc["wants"]
            meta.update(doc)
            on = int(x + ".pidstate" in files and read(root, x + ".pidstate") == "up")
        else:
            needs = doc["include"]
            if k == "link":
                if set(doc) != {"include"}:
                    raise ValueError("release")
                on = int(x + ".current" in files)
                if on and os.readlink(root / (x + ".current")) != x + ".release":
                    raise ValueError("target")
            else:
                if set(doc) != {"include", "enabled"}:
                    raise ValueError("config")
                on = doc["enabled"]
    if (
        type(on) != int
        or on not in (0, 1)
        or type(needs) != list
        or len(needs) > 12
        or any(type(n) != str or n not in kinds for n in needs)
    ):
        raise ValueError("fact")
    opaque = x + ".control" in files
    if opaque and read(root, x + ".control") != "binary-v1":
        raise ValueError("control")
    return dict(kind=k, active=on, needs=sorted(needs), opaque=opaque, meta=meta)


def scan(root, target, full=False, cancel=lambda: False):
    files, kinds = inventory(root)
    info = metadata(root) if "git" in kinds.values() else {}
    result = {}
    pending = [target]
    if full:
        pending += sorted(kinds)
    while pending:
        if cancel():
            raise InterruptedError
        x = pending.pop(0)
        if x in result:
            continue
        if x not in kinds:
            raise ValueError("entity")
        result[x] = inspect(root, files, kinds, x, info)
        pending.extend(result[x]["needs"])
    return dict(nodes=result, files=files, git=info, target=target)
