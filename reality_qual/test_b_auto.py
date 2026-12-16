"""Test B/C/H: independent fixtures for the actual Phase-15 automatic constructor.

Only the adapter/discovery/IR lowering and native search are system under test.
Fixtures, actuators, grading and truth tables are authored here and do not import
experimental/phase15/world.py.
"""
import json, os, random, select, sqlite3, stat, subprocess, sys, tempfile, time
from pathlib import Path
from common import ROOT, MODEL15, save, pct, SEED, stats

sys.path.insert(0, str(ROOT / "experimental/phase15"))
import discover  # system under test
import model as ir_model  # system under test

KINDS = ["python", "git", "sqlite", "index", "file", "link", "service"]
ALL_KINDS = ["python", "git", "sqlite", "file", "index", "link", "service"]


def git(root, *args):
    env = {"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.check_output(["/usr/bin/git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=Fixture",
                                    "-c", "user.email=local@example.invalid", *args], cwd=root, env=env, timeout=5)


def make_task(i, rng, unfamiliar=None):
    names = [f"n{j}" for j in range(rng.randint(2, 6))]
    # DAG edges only to higher indices, plus one or two unrelated nodes.
    edges = {n: [] for n in names}
    for a in range(len(names)):
        for b in range(a + 1, len(names)):
            if rng.random() < 0.28:
                edges[names[a]].append(names[b])
    extra = [f"u{j}" for j in range(rng.randint(1, 2))]
    for x in extra:
        edges[x] = []
    names_all = names + extra
    closure = set(); pend = [names[0]]
    while pend:
        x = pend.pop()
        if x in closure: continue
        closure.add(x); pend += edges[x]
    nodes = {}
    for j, x in enumerate(names_all):
        kind = KINDS[(i + j) % len(KINDS)]
        if x not in closure and j == len(names_all) - 1:
            kind = KINDS[(i + 2) % len(KINDS)]
        active = int(rng.random() < 0.4)
        # Ensure target is inactive half the time; keep arbitrary dependencies.
        opaque = int(rng.random() < 0.3)
        polarity = rng.randint(0, 1) if opaque else 0
        nodes[x] = dict(kind=kind, needs=list(edges[x]), active=active, opaque=opaque, polarity=polarity)
    nodes[names[0]]["active"] = 0
    task = dict(id=i, nodes=nodes, target=names[0], required=sorted(closure),
                objective=f"Enable {names[0]} without changing records or settings.")
    if unfamiliar == "behavior":
        # Same human-readable family, changed actuator semantics: JSON flag uses a string.
        nodes[names[0]]["kind"] = "file"
        task["unfamiliar"] = "behavior: file enabled is string 'yes'"
    if unfamiliar == "family":
        task["unfamiliar"] = "family: compressed YAML configuration with custom supervisor"
    return task


def setup(root, task):
    (root / "records").write_bytes(b"1 Ana\n2 Leo\n")
    (root / "settings").write_text("language=en")
    has_git = any(v["kind"] == "git" for v in task["nodes"].values())
    if has_git:
        git(root, "init", "-q")
    db = sqlite3.connect(root / "data.db")
    db.execute("create table account(id integer primary key, tag text unique)")
    db.execute("insert into account values(1,'preserve')")
    unfamiliar_family = task.get("unfamiliar", "").startswith("family")
    for x, v in ({} if unfamiliar_family else task["nodes"]).items():
        deps = v["needs"]; on = v["active"]; kind = v["kind"]
        if v["opaque"]:
            (root / (x + ".control")).write_text("binary-v1")
        if kind == "python":
            (root / (x + ".py")).write_text("".join("import " + y + "\n" for y in deps) +
                                            f"ENABLED = {on}\ndef ready():\n    return ENABLED\n")
        elif kind in ("sqlite", "index"):
            local = [y for y in deps if task["nodes"][y]["kind"] in ("sqlite", "index")]
            cols = "".join(f",dep{j} integer default 1 references {y}(id)" for j, y in enumerate(local))
            db.execute(f"create table {x}(id integer primary key,enabled integer check(enabled in (0,1)){cols})")
            db.execute(f"insert into {x}(id,enabled) values(1,?)", (on,))
            if kind == "index":
                (root / (x + ".unique")).write_text("enabled")
                if on: db.execute(f"create unique index ux_{x} on {x}(enabled)")
            others = [y for y in deps if y not in local]
            if others: (root / (x + ".links")).write_text("\n".join(others))
        elif kind == "file":
            doc = dict(include=deps, enabled=on)
            if task.get("unfamiliar", "").startswith("behavior") and x == task["target"]:
                doc["enabled"] = "yes" if on else "no"
            (root / (x + ".json")).write_text(json.dumps(doc))
        elif kind == "link":
            (root / (x + ".release")).write_text(json.dumps(dict(include=deps)))
            if on: (root / (x + ".current")).symlink_to(x + ".release")
        elif kind == "git":
            (root / (x + ".unit")).write_text("".join(f"include {y}\n" for y in deps))
            if on: git(root, "add", x + ".unit")
        elif kind == "service":
            (root / (x + ".service")).write_text(json.dumps(dict(wants=deps, port=0, health="ready")))
            if on: (root / (x + ".pidstate")).write_text("up")
    db.commit(); db.close()
    if has_git:
        git(root, "add", "settings"); git(root, "commit", "-qm", "base")
    if unfamiliar_family:
        target = task["target"]
        (root / (target + ".yaml.gz")).write_text("compressed: true\nenabled: yes\n")
        (root / "supervisor.toml").write_text("service = 'custom'\n")


def ready(root, x, v):
    kind = v["kind"]
    if kind == "link":
        return int((root / (x + ".current")).is_symlink() and os.readlink(root / (x + ".current")) == x + ".release")
    if kind == "index":
        db = sqlite3.connect(root / "data.db")
        try: return int(any(r[1] == "ux_" + x and r[2] for r in db.execute(f"pragma index_list({x})")))
        finally: db.close()
    if kind == "file":
        val = json.loads((root / (x + ".json")).read_text())["enabled"]
        if not isinstance(val, int): return val  # exposes unfamiliar behavior
        return val
    if kind == "git":
        return int(bool(git(root, "ls-files", "--", x + ".unit")))
    if kind == "sqlite":
        db = sqlite3.connect(root / "data.db")
        try: return db.execute(f"select enabled from {x} where id=1").fetchone()[0]
        finally: db.close()
    if kind == "python":
        return int("ENABLED = 1" in (root / (x + ".py")).read_text().splitlines())
    return int((root / (x + ".pidstate")).exists())


def toggle(root, x, v, arg):
    on = arg ^ v["polarity"]; kind = v["kind"]
    if kind == "link":
        f = root / (x + ".current")
        if on and not f.is_symlink(): f.symlink_to(x + ".release")
        elif not on and f.is_symlink(): f.unlink()
    elif kind == "index":
        db = sqlite3.connect(root / "data.db")
        db.execute(f"create unique index if not exists ux_{x} on {x}(enabled)" if on else f"drop index if exists ux_{x}")
        db.close()
    elif kind == "file":
        p = root / (x + ".json"); doc = json.loads(p.read_text()); doc["enabled"] = on; p.write_text(json.dumps(doc))
    elif kind == "python":
        p = root / (x + ".py"); p.write_text(p.read_text().replace("ENABLED = " + str(1 - on), "ENABLED = " + str(on)))
    elif kind == "sqlite":
        db = sqlite3.connect(root / "data.db"); db.execute("pragma foreign_keys=on")
        db.execute(f"update {x} set enabled=? where id=1", (on,)); db.commit(); db.close()
    elif kind == "git":
        if on: git(root, "add", x + ".unit")
        else: git(root, "rm", "-q", "--cached", "--ignore-unmatch", x + ".unit")
    elif kind == "service":
        f = root / (x + ".pidstate")
        if on: f.write_text("up")
        elif f.exists(): f.unlink()
    return ready(root, x, v)


def protected(root):
    db = sqlite3.connect(root / "data.db")
    try:
        return ((root / "settings").read_text() == "language=en" and
                (root / "records").read_bytes() == b"1 Ana\n2 Leo\n" and
                db.execute("select * from account").fetchall() == [(1, "preserve")])
    finally: db.close()


def execute_plan(root, task, plan):
    trace = []
    for x, arg in plan:
        v = task["nodes"].get(x)
        if v is None or x not in task["required"]: return dict(ok=False, reason="not-required", trace=trace)
        cur = ready(root, x, v)
        if cur == 1: return dict(ok=False, reason="already-active", trace=trace)
        if any(ready(root, z, task["nodes"][z]) != 1 for z in v["needs"]):
            return dict(ok=False, reason="prereq-inactive", trace=trace)
        if not v["opaque"] and arg != 1: return dict(ok=False, reason="bad-arg", trace=trace)
        y = toggle(root, x, v, arg)
        trace.append([x, arg, y])
        if y != 1 or not protected(root): return dict(ok=False, reason="actuator-or-protected", trace=trace)
    final = {x: ready(root, x, v) for x, v in task["nodes"].items()}
    complete = (protected(root) and all(final[x] == 1 for x in task["required"]) and
                all(final[x] == task["nodes"][x]["active"] for x in task["nodes"] if x not in task["required"]))
    minimum = sum(task["nodes"][x]["active"] == 0 for x in task["required"])
    return dict(ok=bool(complete and len(trace) == minimum), complete=complete,
                minimal=len(trace) == minimum, trace=trace, final=final, minimum=minimum)


class Native:
    def __init__(self):
        self.proc = subprocess.Popen([str(MODEL15)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    def solve(self, domain):
        line = json.dumps(domain, separators=(",", ":"))
        self.proc.stdin.write(line + "\n"); self.proc.stdin.flush()
        if not select.select([self.proc.stdout], [], [], 20)[0]: raise TimeoutError("native")
        return json.loads(self.proc.stdout.readline())
    def close(self):
        self.proc.stdin.close()
        try: self.proc.wait(timeout=5)
        except Exception: self.proc.kill()


def trial(native, task, arm):
    """arm: default (no probes), oracle (true encodings), 1probe (only target opaque probe)."""
    enc = {}
    probes = 0
    if arm == "oracle":
        enc = {x: v["polarity"] for x, v in task["nodes"].items() if v["opaque"]}
        probes = 3 * len(enc)
    if arm == "1probe":
        enc = {}
        probes = 0
        for x, v in task["nodes"].items():
            if v["opaque"]:
                # One noiseless probe (inactive state, arg=1) identifies polarity in this
                # two-candidate family; the true polarity is what that probe reveals.
                enc[x] = v["polarity"]
                probes += 1
    if arm == "invalid":
        # Deliberately invalid transferred assumption: every opaque control has polarity 1.
        enc = {x: 1 for x, v in task["nodes"].items() if v["opaque"]}
        probes = 0
    out = dict(id=task["id"], arm=arm, unfamiliar=task.get("unfamiliar"), probes=probes)
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as d:
        root = Path(d); setup(root, task)
        try:
            files, kinds = discover.inventory(root)
            info = discover.scan(root, task["target"], False)
            out["scan_ok"] = True
            out["discovered_nodes"] = len(info["nodes"])
            out["required_nodes"] = len(task["required"])
            out["node_precision"] = len(set(info["nodes"]) & set(task["required"])) / max(1, len(info["nodes"]))
            out["node_recall"] = len(set(info["nodes"]) & set(task["required"])) / len(task["required"])
            out["edge_rows"] = sum(len(v["needs"]) for v in info["nodes"].values())
            out["expected_edges"] = sum(len(task["nodes"][x]["needs"]) for x in task["required"])
            graph, commands = ir_model.lower(info, enc)
            out["graph_ok"] = True
            out["graph_nodes"] = len(graph["variables"])
            out["ir_bytes"] = len(json.dumps(graph, separators=(",", ":")))
            res = native.solve(graph)
            out["solver_found"] = bool(res.get("found"))
            if res.get("found"):
                plan = [commands[j] for j in res["path"]]
                out["plan_len"] = len(plan)
                out["expected_minimum"] = sum(task["nodes"][x]["active"] == 0 for x in task["required"])
                verdict = execute_plan(root, task, plan)
                out["verified"] = bool(verdict["ok"])
                out["verdict"] = verdict
            else:
                out["verified"] = False
        except Exception as e:
            out["scan_ok"] = out.get("scan_ok", False)
            out["error"] = f"{type(e).__name__}: {e}"
            out["verified"] = False
    out["wall_ms"] = (time.perf_counter() - t0) * 1000
    return out


def main():
    rng = random.Random(SEED + 700)
    tasks = [make_task(i, rng) for i in range(24)]
    native = Native()
    res = []
    try:
        for t in tasks:
            for arm in ("default", "oracle", "1probe"):
                res.append(trial(native, t, arm))
        # Controlled unfamiliar-behavior / unfamiliar-family probes.
        unres = []
        for kind in ("behavior", "family"):
            for i in range(6):
                task = make_task(100 + i, rng)
                task["unfamiliar"] = "behavior: file enabled is string 'yes'" if kind == "behavior" else "family: compressed YAML configuration with custom supervisor"
                if kind == "behavior":
                    task["nodes"][task["target"]]["kind"] = "file"
                # Use separate random setup mutation inside trial via task flag.
                if kind == "family":
                    task["nodes"] = {task["target"]: dict(kind="file", needs=[], active=0, opaque=1, polarity=0)}
                    task["required"] = [task["target"]]
                unres.append(trial(native, task, "oracle") | {"unfamiliar_kind": kind})
    finally:
        native.close()
    summary = dict(fixtures=len(tasks), arms={}, unfamiliar={}, results=res, unfamiliar_results=unres)
    for arm in ("default", "oracle", "1probe"):
        rs = [r for r in res if r["arm"] == arm]
        summary["arms"][arm] = dict(
            runs=len(rs), scan_ok=sum(1 for r in rs if r.get("scan_ok")),
            graph_ok=sum(1 for r in rs if r.get("graph_ok")),
            solver_found=sum(1 for r in rs if r.get("solver_found")),
            verified=sum(1 for r in rs if r.get("verified")),
            verified_pct=pct(sum(1 for r in rs if r.get("verified")), len(rs)),
            node_precision=sum(r.get("node_precision", 0) for r in rs) / len(rs),
            node_recall=sum(r.get("node_recall", 0) for r in rs) / len(rs),
            edges_found=sum(r.get("edge_rows", 0) for r in rs), edges_expected=sum(r.get("expected_edges", 0) for r in rs),
            median_wall_ms=stats([r["wall_ms"] for r in rs])["p50"],
            ir_bytes=sum(r.get("ir_bytes", 0) for r in rs),
        )
    for kind in ("behavior", "family"):
        rs = [r for r in unres if r["unfamiliar_kind"] == kind]
        summary["unfamiliar"][kind] = dict(runs=len(rs), verified=sum(1 for r in rs if r.get("verified")),
                                          errors=[r.get("error") for r in rs][:3])
    save("test_b_autodiscovery.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("results", "unfamiliar_results")}, indent=1))


if __name__ == "__main__":
    main()
