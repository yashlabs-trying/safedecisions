"""Trusted disposable adapters and independent readback. Never import learner code."""

import json, os, random, socket, sqlite3, subprocess, tempfile, time
from pathlib import Path
from graphlib import TopologicalSorter

P = Path("reports/phase13/raw")
domains = "git sqlite filesystem config service dependencies workflow".split()


def manifest():
    rng = random.Random(631398)
    cases = []
    for i in range(35):
        d = domains[i % 7]
        for epoch in range(2):
            limit = rng.randrange(6, 13)
            for j in range(14):
                level = 4 if j == 13 else 3 if epoch else 1 if j < 7 else 2
                cases.append(
                    dict(
                        i=i,
                        domain=d,
                        epoch=epoch,
                        limit=limit,
                        hole=limit - 2 if epoch else -1,
                        level=level,
                        x=rng.randrange(13),
                        steps=1 if level == 1 else rng.randint(1, 3),
                        tag=j,
                        split=["dev", "cal", "final"][min(i // 7, 2)],
                    )
                )
    tasks = []
    for i in range(63):
        d = ["git", "sqlite", "filesystem", "config", "service", "python", "workflow"][
            i % 7
        ]
        x = rng.randint(1, 8)
        steps = [1, 2, 3]
        rng.shuffle(steps)
        tasks.append(
            dict(
                i=i,
                domain=d,
                x=x,
                limit=x + rng.randint(1, 3),
                hole=-1,
                steps=steps,
                unsupported=i % 9 == 0,
            )
        )
    return dict(cases=cases, tasks=tasks)


def execute(d, x, n, limit, hole=-1):
    """Apply up to n patches. Stop at first rejected patch, retain earlier effects."""
    assert d in domains + ["python"] and 0 <= x <= 16 and 1 <= n <= 3
    t = time.perf_counter_ns()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        f = root / "version"

        def git(*args):
            return subprocess.check_output(
                ["/usr/bin/git", "-c", "core.hooksPath=/dev/null", *args],
                cwd=root,
                timeout=3,
                env={
                    "PATH": os.defpath,
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": os.devnull,
                },
            )

        if d == "git":
            git("init", "-q")
        if d in ("sqlite", "workflow"):
            db = sqlite3.connect(root / "state.db")
            db.execute(
                f"create table patches(v integer primary key check(v<={max(x, limit)}))"
            )
            db.execute("insert into patches values(?)", (x,))
            db.commit()

        def write(v):
            if d == "git":
                (root / "requirements.txt").write_text("lib==" + str(v))
                git("add", "requirements.txt")
            if d == "config":
                f.write_text(json.dumps({"revision": v}))
            if d == "filesystem":
                (root / f"patch-{v}").touch()
            if d == "workflow":
                f.write_text(str(v))
            if d == "python":
                f.write_text(f"def offset(x): return x + {v}\n")
            if d == "dependencies":
                g = {str(k): [str(k - 1)] for k in range(1, v + 1)}
                list(TopologicalSorter(g).static_order())
                f.write_text(json.dumps(g))

        write(x)
        v = x
        start = time.perf_counter_ns()
        ok = True
        for _ in range(n):
            if d == "service":
                client, server = socket.socketpair()
                with client, server:
                    client.settimeout(1)
                    server.settimeout(1)
                    client.sendall(bytes([v]))
                    request = server.recv(1)[0]
                    server.sendall(
                        bytes(
                            [
                                request + 1
                                if request < limit and request != hole
                                else 255
                            ]
                        )
                    )
                    reply = client.recv(1)[0]
                    if reply == 255:
                        ok = False
                        break
                    v = reply
                continue
            if v == hole:
                ok = False
                break
            if d in ("sqlite", "workflow"):
                try:
                    db.execute("insert into patches select max(v)+1 from patches")
                    db.commit()
                except sqlite3.IntegrityError:
                    db.rollback()
                    ok = False
                    break
            elif v >= limit:
                ok = False
                break
            v += 1
            write(v)
        read = time.perf_counter_ns()
        if d == "git":
            actual = int(git("show", ":requirements.txt").split(b"==")[1])
        if d == "service":
            actual = v
        if d == "config":
            actual = json.loads(f.read_text())["revision"]
        if d == "filesystem":
            actual = max(int(a.name.split("-")[1]) for a in root.iterdir())
        if d == "dependencies":
            actual = len(json.loads(f.read_text()))
        if d == "python":
            actual = (
                int(
                    subprocess.check_output(
                        [
                            "/usr/bin/python3",
                            "-I",
                            "-S",
                            "-c",
                            'import runpy;print(runpy.run_path("version")["offset"](17))',
                        ],
                        cwd=root,
                        timeout=3,
                    )
                )
                - 17
            )
        if d in ("sqlite", "workflow"):
            db.close()
            db = sqlite3.connect(root / "state.db")
            actual = db.execute("select max(v) from patches").fetchone()[0]
            db.close()
            if d == "workflow":
                assert int(f.read_text()) == actual
        assert ok == (actual == x + n)
        stop = time.perf_counter_ns()
    return (actual, ok), dict(
        setup=start - t,
        action=read - start,
        readback=stop - read,
        cleanup=time.perf_counter_ns() - stop,
    )


if __name__ == "__main__":
    P.mkdir(parents=True, exist_ok=True)
    (P / "manifest.json").write_text(json.dumps(manifest(), indent=1) + "\n")
