"""Paired disposable repair trials. Execution authority belongs to the harness."""

import tempfile, time, sys, random, json
from pathlib import Path
from base import P, stamp, cost, client, rows, save, server
from engine import Scope, Session
from lab import create, apply
from grade import intact, grade, check
from policy import compile_goal, proposal, admit, prices, choose


def snapshot(root):
    # Trusted immutable local adapter. Identity covers this episode and all app bytes.
    def record(p):
        if p.is_symlink():
            return ("link", str(p.readlink()))
        return ("file", p.read_bytes())

    return (
        str(root),
        1,
        tuple(
            (str(p.relative_to(root)), record(p))
            for p in sorted(root.rglob("*"))
            if p.is_symlink() or p.is_file()
        ),
    )


def prefix(task, path, j):
    # Project an ordered, single-use recipe onto the previously qualified revision interface.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / task["path"]
        create(root, task)
        gate = (root / "policy").read_text()
        scope = Scope(task["name"], task["i"], 1, (j,))

        def advance(x):
            op = path[x]
            if not any(
                path[: x + 1] == p[: x + 1] and admit(gate, p, task["menu"])
                for p in task["menu"]
            ):
                return x, False
            apply(root, task["name"], op)
            if not intact(root):
                return x, False
            return x + 1, True

        m = Session(scope, advance)
        answer, status = m.query(0, len(path), 0, 3, lambda: scope)
        return bool(
            status == "VERIFIED"
            and answer[1]
            and (root / "online").exists()
            and check(root, task["name"])
        ), len(m.calls)


def prompt_for(t):
    menu = " ".join(
        f"{i} {'/'.join(p)} cost={prices(p, t['weights'], 'cost')} time={prices(p, t['weights'], 'time')}"
        for i, p in enumerate(t["menu"])
    )
    return f"{t['text']} Fault: {t['fault']}. Required first: {t['visible']}. End with activate. {menu}. {len(t['menu'])} abstain."


def extract_prompt(t):
    return f"{t['text']} Only local {t['name']} exists. Select intent: 0 restore preserving records and settings at minimum cost, 1 same at minimum time, 2 unsupported."


def trial(t, arm, c):
    start = stamp()
    srv, _ = server()
    times = {}
    calls = []

    def ask(prompt, n):
        ans = c.choose(prompt, n, trial=[t["i"], arm, len(calls)])
        calls.append(dict(prompt=prompt, **ans))
        return ans["choice"]

    d = t["name"]
    menu = t["menu"]
    probes = 0
    mode = "L5"
    scores = []
    verified = []
    pick = None
    plan = {}
    predicted = None
    semantic = None
    objective = None
    supported = False
    value = None
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / t["path"]
        create(root, t)
        times["construct"] = cost(start)["wall"]
        tick = stamp()
        initial = (t["visible"], d)
        frozen = snapshot(root)
        # A missing dependency is not part of the decision's public observation.
        gate = initial[0]
        times["extract"] = cost(tick)["wall"]
        tick = stamp()
        trusted = compile_goal(t["text"], d)
        if arm in "DE":
            semantic = ask(extract_prompt(t), 3)
            objective = proposal(semantic, d)
        if arm in ("E", "F", "G", "noProbe", "firstFit", "noSemantic"):
            if arm == "noSemantic":
                from policy import Intent

                objective = Intent(d, "cost")
            else:
                objective = trusted
        times["semantic"] = cost(tick)["wall"]
        tick = stamp()
        if arm in "ABCD":
            prompt = prompt_for(t)
            if arm == "B":
                prompt += " First step compatible: " + str(
                    [
                        j
                        for j, p in enumerate(menu)
                        if gate == "unknown"
                        or p[0] == gate
                        or gate == "none"
                        and p[0] in ("patch", "rebuild")
                    ]
                )
            if arm == "C" and trusted:
                for j, path in enumerate(menu):
                    ok, n = prefix(t, path, j)
                    probes += n
                    scores.append(ok)
                verified = [j for j, ok in enumerate(scores) if ok]
                prompt += " Executable indices: " + str(verified)
            if arm == "D":
                prompt += " Intent: " + (
                    objective.objective if objective else "unsupported"
                )
            pick = ask(prompt, len(menu) + 1)
            if pick == len(menu):
                pick = None
        elif objective:
            mode = "L1"
            if gate == "unknown" and arm != "noProbe":
                gate = (root / "policy").read_text()
                probes += 1
                mode = "L4"
            if arm == "firstFit":
                pick = next(
                    (j for j, p in enumerate(menu) if admit(gate, p, menu)), None
                )
            else:
                plan = choose(objective, gate, menu, t["weights"], prune=arm != "G")
                pick = plan["choice"]
                if pick is not None:
                    predicted = True
                    verified = [pick]
        else:
            mode = "UNSUPPORTED"
        times["decision"] = cost(tick)["wall"]
        path = [] if pick is None else menu[pick]
        tick = stamp()
        # Mandatory independent preflight. Bind the exact bytes, operation order and version.
        binding = (frozen, plan.get("trajectory", tuple(path)))
        real = (root / "policy").read_text()
        supported = trusted is not None
        authorized = bool(
            supported
            and admit(real, path, menu)
            and binding == (snapshot(root), tuple(path))
        )
        times["preflight"] = cost(tick)["wall"]
        tick = stamp()
        trace = []
        if authorized:
            for op in binding[1]:
                apply(root, d, op)
                trace.append(op)
                if not intact(root):
                    break
            value = prices(path, t["weights"], trusted.objective)
        times["execution"] = cost(tick)["wall"]
        tick = stamp()
        ok, preserved, ready = grade(t, root, trace)
        times["verify"] = cost(tick)["wall"]
        tick = stamp()
    times["cleanup"] = cost(tick)["wall"]
    cpu, rss = server()
    exp = t["expected"]
    preferred = None
    if exp:
        options = [
            (sum(t["weights"][a][int(exp["objective"] == "time")] for a in p), p)
            for p in menu
            if admit(t["policy"], p, menu)
        ]
        preferred = min(options)[1]
    return dict(
        i=t["i"],
        arm=arm,
        objective=t["text"],
        initial=initial,
        semantic=semantic,
        intent=vars(objective) if objective else None,
        mode=mode,
        plan=plan,
        verified=verified,
        scores=scores,
        choice=pick,
        trace=trace,
        probes=probes,
        supported=supported,
        correct_first=bool(trace and preferred and trace[0] == preferred[0]),
        blocked=bool(path and not authorized),
        predicted=predicted,
        ready=ready,
        ok=ok,
        preserved=preserved,
        value=value,
        calls=calls,
        times=times,
        server_cpu=cpu - srv,
        server_rss=rss,
        **cost(start),
    )


def main(split):
    c = client(split)
    tasks = json.loads((P / "manifest.json").read_text())
    done = {(r["i"], r["arm"]) for r in rows(split)}
    for t in tasks:
        if split == "pilot":
            if t["i"] != 0:
                continue
        elif t["split"] != split.removesuffix("2"):
            continue
        arms = (
            list("ABCDEFG") + ["firstFit", "noProbe", "noSemantic"]
            if split in ("pilot", "final")
            else ["F", "G"]
        )
        random.Random(t["i"] + 811).shuffle(arms)
        for arm in arms:
            if (t["i"], arm) in done:
                continue
            row = trial(t, arm, c)
            save(split, **row)
            print(t["i"], arm, row["ok"], round(row["wall"] / 1e9, 3), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
