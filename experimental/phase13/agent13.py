"""One attempt, typed choices only. Replay all arms in fresh directories."""

import json, os, subprocess, random, sys, time
from common import schema, stamp, cost
from fixtures13 import P, execute
import local_model
from evaluate import Learner, Budget
from language import graph
from engine import Scope, Session

local_model.OUT = P


def native(x, steps, limit):
    # All potentially visited states, compiled and checked against reference.
    spec = graph(schema(), {"advance": (((0, "<", limit),), ((0, "+", 1),))}, (x,))
    for j in range(3):
        spec["actions"].append(
            dict(name=f"init{j}", effects=[dict(target="v0", value=str(x + j))])
        )
    res = json.loads(
        subprocess.check_output(
            ["target/p12/native"],
            input=json.dumps(
                dict(domain=spec, actions=1, states=3, repeats=1)
            ).encode(),
            timeout=10,
        )
    )
    return [all(y is not None for y in res["answers"][:n]) for n in steps]


def server():
    if "SERVER_PID" not in os.environ:
        return 0, 0
    root = "/proc/" + os.environ["SERVER_PID"]
    fields = open(root + "/stat").read().split()
    return sum(map(int, fields[13:15])) / os.sysconf("SC_CLK_TCK"), int(
        open(root + "/status").read().split("VmHWM:")[1].split()[0]
    )


def trial(task, arm, client):
    d, x, h, ns, i = [task[k] for k in ["domain", "x", "limit", "steps", "i"]]
    t = stamp()
    calls = []

    def step(a, n=1):
        y, c = execute(d, a, n, h)
        calls.append([a, n, y, c])
        return y

    supported = not task["unsupported"]
    prompt = (
        f"{d}: revision {x}, maximum {h}. Choose the longest patch that fits. Options (steps): "
        + ", ".join(f"{j}={n}" for j, n in enumerate(ns))
        + "."
    )
    hints = None
    if arm == "B":
        prompt += f" First step allowed: {x < h}."
    if arm == "C" and supported:
        hints = native(x, ns, h)
    if arm == "D" and supported:
        m = Learner(schema())
        pool = [((v,), "advance") for v in range(16)]
        b = Budget(["advance"], maximum=16)
        while b.left:
            q = m.next_query(pool, b)
            if not q:
                break
            a, op = q
            b.charge(op)
            y, ok = step(a[0])
            m.observe(a, op, (y,) if ok else None)
        hints = [
            all(
                isinstance(m.predict((a,), "advance")[0], tuple)
                for a in range(x, x + n)
            )
            for n in ns
        ]
    if arm in "EF" and supported:
        key = Scope(d, i, 1, (h,))
        m = Session(key, step)
        hints = [m.query(x, n, 0, 3, lambda: key)[0][1] for n in ns]
    if arm == "R":
        hints = [step(x, n)[1] for n in ns]
    if hints is not None:
        prompt += (
            " Simulation: "
            + ", ".join(
                f"{j} " + ("fits" if v else "fails") for j, v in enumerate(hints)
            )
            + "."
        )
    planning = cost(t)
    srv, mem = server()
    result = {}
    if arm in "FRP":
        choice = max(
            (j for j, n in enumerate(ns) if (hints[j] if hints else x + n <= h)),
            key=ns.__getitem__,
            default=None,
        )
    else:
        result = client.choose(prompt, 3, trial=[i, arm])
        choice = result["choice"]
    cpu, rss = server()
    blocked = choice is not None and x + ns[choice] > h
    actual, execution = (
        (None, None) if blocked or choice is None else execute(d, x, ns[choice], h)
    )
    ok = actual == (h, True)
    return dict(
        i=i,
        arm=arm,
        supported=supported,
        choice=choice,
        ok=ok,
        blocked=blocked,
        actual=actual,
        physical=calls,
        execution=execution,
        planning=planning,
        prompt=prompt,
        simulated=3 if hints and arm != "R" else 0,
        model=result,
        server_cpu=cpu - srv,
        server_rss=rss,
        **cost(t),
    )


if __name__ == "__main__":
    tasks = json.loads((P / "manifest.json").read_text())["tasks"]
    pilot = "pilot" in sys.argv
    file = "pilot" if pilot else "agents"
    client = local_model.Local(file + "_calls.jsonl", 120000)
    client.until = time.monotonic() + 8900
    path = P / (file + ".jsonl")
    done = (
        {(r["i"], r["arm"]) for r in map(json.loads, path.read_text().splitlines())}
        if path.exists()
        else set()
    )
    for task in [dict(tasks[1], i=900, x=9, limit=10)] if pilot else tasks:
        arms = list("ABCDEFPR")
        random.Random(134 + task["i"]).shuffle(arms)
        for a in arms:
            if (task["i"], a) in done or ("native" in sys.argv and a not in "FPR"):
                continue
            row = trial(task, a, client)
            with path.open("a") as out:
                print(json.dumps(row), file=out)
            print(task["i"], a, row["ok"], round(row["wall"] / 1e9, 3), flush=True)
