"""Pure policy. No access to task IDs, grader, reference procedures or hidden state."""

import re
from dataclasses import dataclass
from language import apply, parse

OPS = ("backup", "lock", "patch", "rebuild", "activate")


@dataclass(frozen=True)
class Intent:
    entity: str
    objective: str
    preserve: tuple = ("records", "settings")
    goal: str = "ready"
    permitted: tuple = OPS
    forbidden: tuple = ("delete", "edit_settings", "remote")
    stop: str = "ready and protected"
    uncertainty: tuple = ()


def compile_goal(text, entity):
    if (
        type(text) != str
        or type(entity) != str
        or len(text) > 512
        or not re.fullmatch("[a-z][a-z0-9_]{0,31}", entity)
    ):
        return None
    clauses = text.lower().strip().removesuffix(".").split(".")
    if len(clauses) != 3:
        return None
    target, safe, opt = (v.strip() for v in clauses)
    match = re.fullmatch(
        r"(?:(?:restore|repair|fix|correct|recover) (\w+)|bring (\w+) back online)",
        target,
    )
    if not match or entity not in match.groups():
        return None
    if safe not in (
        "do not change records or settings",
        "do not change settings or records",
    ) and not re.fullmatch(
        r"(?:preserve|retain|protect|do not change|keep|leave) (records and settings|settings and records)(?: intact| untouched)?",
        safe,
    ):
        return None
    if re.fullmatch("minimize cost|spend least|use the cheapest plan", opt):
        return Intent(entity, "cost")
    if re.fullmatch("prefer lower latency|finish fastest|minimize time", opt):
        return Intent(entity, "time")
    return None


def proposal(index, entity):
    return (
        Intent(entity, ("cost", "time")[index])
        if type(index) == int and index in (0, 1)
        else None
    )


def problem(gate):
    if gate not in ("none", "lock", "backup"):
        return None
    # Phase 12 finite transition language. One monotone phase, no looping.
    actions = {}
    if gate != "none":
        actions[gate] = dict(when=["phase=0"], effects=["phase=1"])
    for a in ("patch", "rebuild"):
        actions[a] = dict(when=["phase=1"], effects=["phase=2"])
    actions["activate"] = dict(when=["phase=2"], effects=["phase=3"])
    return (
        (int(gate == "none"),),
        *parse(
            dict(
                fields={"phase": 3},
                actions=actions,
                documentation="closed local repair",
            )
        ),
    )


def prices(path, weights, objective):
    if (
        type(path) not in (tuple, list)
        or not 1 <= len(path) <= 3
        or objective not in ("cost", "time")
    ):
        raise ValueError("recipe")
    for a in path:
        if (
            type(a) != str
            or a not in OPS
            or a not in weights
            or len(weights[a]) != 2
            or any(type(n) != int or not 0 < n <= 10000 for n in weights[a])
        ):
            raise ValueError("cost")
    return sum(weights[a][int(objective == "time")] for a in path)


def choose(intent, gate, menu, weights, budget=64, prune=True):
    result = dict(
        status="UNKNOWN", transitions=0, expanded=0, pruned=0, hits=0, choice=None
    )
    if intent is None:
        return dict(result, status="UNSUPPORTED")
    model = problem(gate)
    if model is None or not 0 < len(menu) <= 16 or type(budget) != int or budget < 0:
        return result
    start, caps, rules = model
    ordered = sorted(
        (prices(p, weights, intent.objective), j) for j, p in enumerate(menu)
    )
    memo = {}
    best = None
    for bound, j in ordered:
        if prune and best is not None and bound >= best[0]:
            result["pruned"] += 1
            continue
        state = start
        result["expanded"] += 1
        for a in menu[j]:
            if a not in rules or a not in intent.permitted or a in intent.forbidden:
                state = None
                break
            key = (state, a)
            if prune and key in memo:
                result["hits"] += 1
                state = memo[key]
            else:
                if result["transitions"] >= min(budget, 64):
                    return dict(
                        result,
                        status="BEST_WITHIN_BUDGET" if best else "UNKNOWN",
                        incumbent=best,
                    )
                result["transitions"] += 1
                state = apply(rules[a], state, caps)
                memo[key] = state
            if state is None:
                break
        if state == (3,) and best is None:
            best = (bound, j)
    if not best:
        return dict(result, status="INFEASIBLE_IN_MENU")
    return dict(
        result,
        status="OPTIMAL_IN_MENU",
        choice=best[1],
        value=best[0],
        gap=0,
        trajectory=tuple(menu[best[1]]),
    )


def admit(gate, path, menu):
    # Separate allowlist monitor. Never execute a model-generated string.
    if gate not in ("none", "lock", "backup") or type(path) != list or path not in menu:
        return False
    return any(
        path == ([] if gate == "none" else [gate]) + [mode, "activate"]
        for mode in ("patch", "rebuild")
    )
