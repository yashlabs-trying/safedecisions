"""Public CPU discovery interface. Never accepts a command or an endpoint from a schema."""

import itertools
import json
import math
import subprocess
import time
from collections import Counter
from pathlib import Path

from discovery import Learner, facts
from language import apply, digest, graph

NATIVE = Path(__file__).resolve().parents[2] / "target/p12/native"


def from_examples(name, version, examples, limits=None, documentation=""):
    """Infer a tentative bounded manifest from named input/output records.
    A null output denotes a rejected call. Missing observations are not rejections.
    """
    if not 1 <= len(examples) <= 250 or len(json.dumps(examples)) > 262144:
        raise ValueError("log size")
    names = sorted(examples[0]["before"])
    if not 1 <= len(names) <= 8:
        raise ValueError("fields")
    observed = {k: 1 for k in names}
    changes = {}
    trace = []
    for r in examples:
        x, a, y = r["before"], r["action"], r["after"]
        if not isinstance(a, str):
            raise TypeError("action id")
        for state in [x] + ([] if y is None else [y]):
            if sorted(state) != names or any(
                type(v) != int or not 0 <= v <= 16 for v in state.values()
            ):
                raise ValueError("nonuniform state")
            for k, v in state.items():
                observed[k] = max(observed[k], v)
        if y is not None:
            updates = changes.setdefault(a, {})
            for k in names:
                if x[k] != y[k]:
                    updates.setdefault(k, Counter())[y[k] - x[k]] += 1
        trace.append(
            {
                "action": a,
                "before": [x[k] for k in names],
                "after": None if y is None else [y[k] for k in names],
            }
        )
    actions = {}
    for a, updates in changes.items():
        if updates:
            effects = [f"{k}{hist.most_common(1)[0][0]:+d}" for k, hist in updates.items()]
            actions[a] = {"effects": effects, "when": []}
    if not actions:
        raise ValueError("no observed state change")
    fields = observed if limits is None else {k: limits[k] for k in names}
    manifest = {
        "name": name,
        "version": version,
        "partial": True,
        "fields": fields,
        "actions": actions,
        "documentation": documentation,
    }
    obj, report = ingest(
        {"schema": manifest, "trajectories": [[r for r in trace if r["action"] in actions]]}
    )
    report["inferred_updates"] = actions
    report["bounds_source"] = "observed envelope" if limits is None else "caller"
    report["unresolved_actions"] = sorted({r["action"] for r in trace} - actions.keys())
    return obj, report


def ingest(evidence):
    """Normalize a bounded schema, tool manifest and concrete observations.
    State vectors are in schema order. No raw SQL or document text is evaluated.
    """
    if len(json.dumps(evidence)) > 262144:
        raise ValueError("evidence bytes")
    s = json.loads(json.dumps(evidence.get("schema", {})))
    if "fields" not in s:
        columns = evidence.get("columns", [])
        if not columns or any(c.get("type") != "integer" or c.get("minimum") != 0 for c in columns):
            raise ValueError("bounded integer columns required")
        s["fields"] = {c["name"]: c["maximum"] for c in columns}
        if len(s["fields"]) != len(columns):
            raise ValueError("duplicate columns")
    if "actions" not in s:
        tools = evidence["tools"]
        s["actions"] = {
            a["name"]: {
                "effects": a["effects"],
                "when": a.get("when", []),
                "args": a.get("args", {}),
            }
            for a in tools
        }
        if len(s["actions"]) != len(tools):
            raise ValueError("duplicate operation")
    for action in s["actions"].values():
        action.setdefault("when", [])
    s.setdefault("documentation", evidence.get("documentation", ""))
    s.setdefault("partial", True)
    if type(s["partial"]) != bool or not s.get("name") or "version" not in s:
        raise ValueError("identity")
    learner = Learner(s)
    for trace in evidence.get("trajectories", []):
        for r in trace:
            learner.observe(
                tuple(r["before"]), r["action"], None if r["after"] is None else tuple(r["after"])
            )
    return learner, facts(s)


def checked_table(model):
    """Enumerate small models once with both native executors. Only export supported cells."""
    if model.s.get("partial"):
        return {}
    if math.prod(c + 1 for c in model.caps) > 512:
        raise ValueError("state limit")
    actions = {
        a: model.rules[a][v[0]] for a, v in model.live.items() if v and model.checked[a] >= 2
    }
    if not actions:
        return {}
    states = list(itertools.product(*(range(n + 1) for n in model.caps)))
    spec = graph(model.s, actions, states[0])
    for j, x in enumerate(states):
        spec["actions"].append(
            {
                "name": f"init{j}",
                "effects": [{"target": f"v{k}", "value": str(n)} for k, n in enumerate(x)],
            }
        )
    data = json.dumps(
        {"domain": spec, "actions": len(actions), "states": len(states), "repeats": 1}
    ).encode()
    if len(data) > 1048576:
        raise ValueError("native batch limit")
    result = subprocess.run([NATIVE], input=data, capture_output=True, check=True, timeout=35)
    table = {}
    for (x, a), answer in zip(
        itertools.product(states, actions), json.loads(result.stdout)["answers"], strict=True
    ):
        y = None if answer is None else tuple(answer)
        if apply(actions[a], x, model.caps) != y:
            raise ValueError("native disagreement")
        candidate, status, _ = model.predict(x, a)
        if status == "VERIFIED" and candidate == y:
            table[x, a] = y
    return table


class Runtime:
    def __init__(self, learner, calibration=None):
        self.model = learner
        self.calibration = calibration or {}
        self.levels = Counter()
        self.hits = {}
        self.rebuild()

    def rebuild(self):
        self.hits.clear()
        self.table = checked_table(self.model)
        self.version = digest([self.model.s, self.model.audit])
        self.generation = len(self.model.audit)

    def query(self, x, a, *, sandbox=None, budget=None):
        t = time.perf_counter_ns()
        m = self.model
        if len(m.audit) != self.generation:
            self.rebuild()
        prior = self.version
        if not m.valid(x, a):
            raise ValueError("out of domain")
        if (x, a) in self.hits:
            y, status, level = self.hits[x, a], "VERIFIED", "F0"
        elif (x, a) in self.table:
            y, status, level = self.table[x, a], "VERIFIED", "F1"
            if len(self.hits) >= 256:
                self.hits.pop(next(iter(self.hits)))
            self.hits[x, a] = y
        else:
            y, status, level = m.predict(x, a)
            if status == "VERIFIED":
                status = "INFERRED"
        observed = False
        if status != "VERIFIED" and sandbox is not None and budget is not None:
            # Callback is host-owned and must provide isolation and its own hard timeout.
            budget.charge(a)
            response = sandbox(x, a)
            m.observe(x, a, response)
            y, status, level = response, "OBSERVED", "F4"
            observed = True
            self.rebuild()
        self.levels[level] += 1
        return {
            "version": prior,
            "source": "probe" if observed else "simulation",
            "state": x,
            "action": a,
            "predicted": y,
            "status": status,
            "level": level,
            "confidence": self.calibration.get(status),
            "cost_ns": time.perf_counter_ns() - t,
        }


def acquire(learner, pool, budget, sandbox, weights=None):
    """Bounded membership queries. Restrict the pool to safe, resettable cases."""
    if len(pool) > 1024:
        raise ValueError("pool")
    if not all(learner.valid(x, a) for x, a in pool):
        raise ValueError("candidate")
    while budget.left and len(learner.audit) < 250:
        q = learner.next_query(pool, budget, weights)
        if q is None:
            break
        budget.charge(q[1])
        learner.observe(*q, sandbox(*q))
    return learner


def diagnose(learner, client):
    """Optional, local-only escalation. An explanation cannot change any rule."""
    if not learner.audit:
        return None
    event = learner.audit[-1]
    a = event["a"]
    if learner.live[a] or not event["discrepancy"]:
        return None
    causes = [
        "missing precondition",
        "incorrect update",
        "omitted external state",
        "stochastic outcome",
        "unknown",
    ]
    prompt = "Classify this observation discrepancy. Choose a tentative cause only. "
    prompt += json.dumps(
        {"observation": event, "fields": list(learner.s["fields"]), "menu": dict(enumerate(causes))}
    )
    result = client.choose(prompt, len(causes))
    i = result["choice"]
    return dict(
        result, hypothesis=causes[i] if i is not None else "unknown", status="SPECULATIVE", action=a
    )
