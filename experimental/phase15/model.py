"""Monotone unit-cost IR. The stable Rust program owns transition search."""

import json, subprocess, select, time
from discover import IDENT


def refine(probe):
    # Two candidates per bit, direct and inverted. Cross-check the complementary command
    # on an independent replica, then challenge the discovered command on another state.
    start = time.perf_counter_ns()
    evidence = []
    for j, (initial, arg) in enumerate([(0, 1), (1, 0), (1, 1)]):
        actual = probe(initial, arg)
        if type(actual) != int or actual not in (0, 1):
            raise ValueError("invalid evidence")
        evidence.append(dict(initial=initial, arg=arg, observed=actual, prior=arg))
    encodings = [
        b for b in (0, 1) if all(q["observed"] == q["arg"] ^ b for q in evidence)
    ]
    if len(encodings) != 1:
        raise ValueError("conflicting evidence")
    return dict(
        polarity=encodings[0], evidence=evidence, ns=time.perf_counter_ns() - start
    )


def lower(facts, encoding):
    nodes = facts["nodes"]
    names = list(nodes)
    if not 1 <= len(names) <= 12 or any(not IDENT.fullmatch(x) for x in names):
        raise ValueError("shape")
    slots = {x: "v" + str(i) for i, x in enumerate(names)}
    closure = set()
    pending = [facts["target"]]
    while pending:
        x = pending.pop()
        if x in closure:
            continue
        closure.add(x)
        pending += nodes[x]["needs"]
    actions = []
    variables = []
    commands = []
    for x, v in nodes.items():
        s = slots[x]
        variables.append(dict(name=s, type="int", min=0, max=1, default=v["active"]))
        pre = [s + " == 0"] + [slots[y] + " == 1" for y in v["needs"]]
        actions.append(
            dict(name="start" + s, pre=pre, effects=[dict(target=s, value="1")], cost=1)
        )
        commands.append((x, 1 ^ encoding.get(x, 0)))
    goal = " && ".join(slots[x] + " == 1" for x in names if x in closure)
    return dict(
        name="activation",
        variables=variables,
        actions=actions,
        goal=goal,
        invariants=[s + " >= 0 && " + s + " <= 1" for s in slots.values()],
    ), commands


class Native:
    def __init__(self):
        self.proc = subprocess.Popen(
            ["target/p15/model15"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
        )

    def solve(self, domain):
        req = json.dumps(domain, separators=(",", ":")).encode() + b"\n"
        if len(req) > 65536:
            raise ValueError("size")
        self.proc.stdin.write(req)
        self.proc.stdin.flush()
        if not select.select([self.proc.stdout], [], [], 15)[0]:
            raise TimeoutError
        res = json.loads(self.proc.stdout.readline(65536))
        return dict(res, ir_bytes=len(req))

    def close(self):
        self.proc.stdin.close()
        if self.proc.wait(timeout=5):
            raise RuntimeError("native exit")
