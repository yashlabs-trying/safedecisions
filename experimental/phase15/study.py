"""Trusted evaluation driver. Constructor receives a workspace, public request and bounded callback."""

import json, time, sys, tempfile, resource, random
from pathlib import Path
from world import P, setup, grade, ready, execute, toggle
from discover import inventory, scan, goal
from model import Native, refine, lower
from neural import order, propose

sys.path.insert(0, "experimental/phase14")
sys.path.insert(0, "experimental/phase12")
from policy import compile_goal


def clock():
    c = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + c.ru_utime + c.ru_stime


def sample(t, x, initial, arg):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        setup(root, t)
        v = t["nodes"][x]
        if v["active"] != initial:
            toggle(root, x, v, initial ^ v["polarity"])
        assert ready(root, x, v["kind"]) == initial
        return toggle(root, x, v, arg)


def physical(t, nodes):
    # Explore without state-transition forecasts. Deferred operations are logged as attempts.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        setup(root, t)
        attempts = []
        path = []
        left = set(nodes)
        for _ in range(12):
            if not left:
                break
            for x in sorted(left):
                v = nodes[x]
                if ready(root, x, v["kind"]):
                    left.remove(x)
                    continue
                for arg in [1, 0] if v["opaque"] else [1]:
                    got = execute(root, t, [(x, arg)])
                    attempts.append([x, arg, got])
                    if got and got[0][2]:
                        path.append((x, arg))
                        left.remove(x)
                        break
                    if not got:
                        break
        return path, attempts


def trial(t, arm, native):
    def rust_cpu():
        import os

        fields = Path("/proc", str(native.proc.pid), "stat").read_text().split()
        return sum(map(int, fields[13:15])) / os.sysconf("SC_CLK_TCK")

    native_start = rust_cpu()
    begin = time.perf_counter_ns()
    c = clock()
    ticks = {}
    last = begin

    def mark(k):
        nonlocal last
        end = time.perf_counter_ns()
        ticks[k] = end - last
        last = end

    info = None
    plan = []
    claims = {}
    probes = []
    inference = None
    graph = None
    result = {}
    blocked = False
    commands = []
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        setup(root, t)
        mark("setup")
        files, kinds = inventory(root)
        mark("inventory")
        text = t["objective"]
        intent = goal(text, kinds)
        if arm == "A":
            old = [x for x in kinds if compile_goal(text, x)]
            # No certified menu exists in the Phase 14 patch vocabulary for these operations.
            intent = old or None
        if arm == "G":
            intent = dict(entity=t["target"]) if t["eligible"] else None
        if arm == "E":
            inference = propose(text, sorted(kinds))
        mark("interpret")
        if arm == "B":
            info = scan(root, sorted(kinds)[0], True)
            mark("discover")
            plan, inference = order(text, info["nodes"])
        elif arm != "A" and intent:
            target = intent["entity"]
            if arm == "G":
                info = dict(
                    nodes={
                        x: {k: v[k] for k in ("kind", "active", "needs", "opaque")}
                        for x, v in t["nodes"].items()
                        if x in t["required"]
                    },
                    target=target,
                )
            else:
                info = scan(root, target, arm == "full")
            mark("discover")
            if arm == "real":
                plan, probes = physical(t, info["nodes"])
            else:
                unknown = [
                    x
                    for x, v in info["nodes"].items()
                    if v["opaque"] or arm == "always"
                ]
                for x in unknown:
                    if arm == "G":
                        claims[x] = dict(polarity=t["nodes"][x]["polarity"])
                    elif arm != "C":
                        claims[x] = refine(
                            lambda initial, arg: sample(t, x, initial, arg)
                        )
                        probes += claims[x]["evidence"]
                mark("probe")
                if not unknown or claims:
                    graph, commands = lower(
                        info, {x: v["polarity"] for x, v in claims.items()}
                    )
                    mark("construct")
                    result = native.solve(graph)
                    if result["found"]:
                        plan = [commands[j] for j in result["path"]]
        mark("decide")
        # Roles separate. No expected solution is used by automatic planning.
        if info and arm not in ("G", "B"):
            blocked = info != scan(root, info["target"], arm == "full")
        mark("revalidate")
        trace = execute(root, t, plan) if not blocked else []
        mark("execute")
        verdict = grade(root, t, trace)
        mark("grade")
    mark("cleanup")
    cpu = (
        clock() - c + (inference["cpu"] if inference else 0) + rust_cpu() - native_start
    )
    # Independent metrics computed after trial timing.
    expected = {x: t["nodes"][x]["active"] for x in t["required"]}
    fidelity = []
    if result.get("found"):
        order_ids = list(info["nodes"])
        for j, (x, a) in enumerate(plan):
            expected[x] = a ^ t["nodes"][x]["polarity"]
            state = result["states"][j + 1]
            fidelity.append(
                all(state[order_ids.index(y)] == on for y, on in expected.items())
            )
    initial_errors = [
        x
        for x in t["required"]
        if t["nodes"][x]["polarity"] and not t["nodes"][x]["active"]
    ]
    return dict(
        id=t["id"],
        arm=arm,
        category=t["category"],
        intent=intent,
        info=info,
        claims=claims,
        graph=graph,
        commands=commands,
        solver=result,
        plan=plan,
        trace=trace,
        blocked=blocked,
        physical=probes,
        inference=inference,
        verdict=verdict,
        initial_errors=initial_errors,
        fidelity=fidelity,
        wall=last - begin,
        cpu=cpu,
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        times=ticks,
    )


def main(split):
    tasks = json.loads((P / "manifest.json").read_text())
    path = P / (split + ".jsonl")
    done = (
        {(r["id"], r["arm"]) for r in map(json.loads, path.read_text().splitlines())}
        if path.exists()
        else set()
    )
    native = Native()
    try:
        for t in tasks:
            if split == "pilot":
                if t["id"] not in (0, 7):
                    continue
            elif split == "models":
                if t["split"] != "final":
                    continue
            elif split.removesuffix("2") != t["split"]:
                continue
            arms = (
                ["B", "E"]
                if split == "models"
                else ["F", "G"]
                if split.removesuffix("2") in ("dev", "diag")
                else ["A", "C", "D", "F", "G", "full", "real", "always"]
            )
            if split == "pilot":
                arms += ["B", "E"]
            random.Random(880 + t["id"]).shuffle(arms)
            for a in arms:
                if (t["id"], a) in done:
                    continue
                row = trial(t, a, native)
                with path.open("a") as f:
                    print(json.dumps(row), file=f)
                print(
                    t["id"],
                    a,
                    row["verdict"]["ok"],
                    round(row["wall"] / 1e6, 2),
                    flush=True,
                )
    finally:
        native.close()


if __name__ == "__main__":
    main(sys.argv[1])
