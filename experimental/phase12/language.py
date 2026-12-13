"""A finite typed DSL. No free-form source or expressions enter the engine."""

import hashlib
import itertools
import json
import operator
import re

OPS = {"=": operator.eq, "<": operator.lt, ">=": operator.ge}


def digest(x):
    return hashlib.sha256(json.dumps(x, separators=(",", ":")).encode()).hexdigest()


def parse(s):
    if len(json.dumps(s)) > 65536:
        raise ValueError("schema bytes")
    fields = s["fields"]
    if not 1 <= len(fields) <= 8 or not 1 <= len(s["actions"]) <= 16:
        raise ValueError("shape")
    if not all(re.fullmatch("[a-z][a-z0-9_]{0,23}", k) for k in [*fields, *s["actions"]]):
        raise ValueError("name")
    if any(type(n) != int or not 1 <= n <= 16 for n in fields.values()):
        raise ValueError("integer bounds")
    if not isinstance(s["documentation"], str) or len(s["documentation"]) > 1024:
        raise ValueError("documentation")
    names = list(fields)

    def term(text, effect):
        if not effect and "+" in text:
            m = re.fullmatch(r"([a-z0-9_]+(?:\+[a-z0-9_]+){1,7})(<|>=|=)([0-9]{1,3})", text)
            if not m:
                raise ValueError("aggregate guard")
            return (tuple(names.index(k) for k in m[1].split("+")), m[2], int(m[3]))
        match = re.fullmatch(r"([a-z][a-z0-9_]*)(>=|[<=>:+-])([a-z][a-z0-9_]*|[0-9]{1,2})", text)
        if not match:
            raise ValueError("syntax")
        key, op, value = match.groups()
        if op not in (("+", "-", "=", ":") if effect else ("=", "<", ">=")):
            raise ValueError("operator")
        if value.isdigit():
            if op == ":" or int(value) > 16:
                raise ValueError("literal")
            rhs = int(value)
        else:
            if effect and op != ":":
                raise ValueError("copy")
            rhs = names.index(value) + 100
        return (names.index(key), op, rhs)

    actions = {}
    for name, a in s["actions"].items():
        if set(a) - {"when", "effects", "args"} or len(a["when"]) > 4:
            raise ValueError("shape")
        if any(type(v) != int or not 0 <= v <= 16 for v in a.get("args", {}).values()):
            raise ValueError("parameter")
        effects = tuple(term(x, True) for x in a["effects"])
        if not 1 <= len(effects) <= 8 or len({e[0] for e in effects}) != len(effects):
            raise ValueError("writes")
        actions[name] = (tuple(term(x, False) for x in a["when"]), effects)
    return tuple(fields.values()), actions


def bank(s):
    caps, actions = parse(s)
    # Ordered candidates. A predicate can compare two entities or a scalar threshold.
    literals = [
        (i, op, n) for i, c in enumerate(caps) for op in OPS for n in range(c + 1) if op == "=" or n
    ]
    literals.extend((i, "<", 100 + j) for i in range(len(caps)) for j in range(len(caps)) if i != j)
    out = {}
    for name, (g, e) in actions.items():
        rules = [(g, e), ((), e)]
        # Optional conditional deltas over observed Boolean features. This family
        # is opt-in to avoid multiplying every environment's hypothesis space.
        if s.get("conditional") is True:
            for i, op, n in e:
                if op not in ("+", "-"):
                    continue
                for j, cap in enumerate(caps):
                    if j == i or cap != 1:
                        continue
                    for amount in (0, 1, 2):
                        if amount == n:
                            continue
                        alt = (i, "?", (j, op, amount, n))
                        rules.append((g, tuple(alt if x[0] == i else x for x in e)))
        for i, op, n in e:
            for alt in [(i, "+", 1), (i, "+", 2), (i, "-", 1), (i, "=", 0), (i, "=", 1)]:
                rules.append((g, tuple(alt if x[0] == i else x for x in e)))
        for lit in literals:
            rules.extend([((lit,), e), (g + (lit,), e)])
        for pair in itertools.combinations([v for v in literals if v[1] == "=" or v[2] >= 100], 2):
            if pair[0][0] != pair[1][0]:
                rules.append((pair, e))
        out[name] = list(dict.fromkeys(rules))[:384]
    return out


def apply(rule, x, caps):
    g, e = rule
    for i, op, v in g:
        if op == "or":
            if not any(OPS[test](x[j], rhs) for j, test, rhs in i):
                return None
            continue
        lhs = sum(x[j] for j in i) if isinstance(i, tuple) else x[i]
        if not OPS[op](lhs, x[v - 100] if v >= 100 and not isinstance(i, tuple) else v):
            return None
    y = list(x)
    for i, op, n in e:
        if op == "?":
            j, op, on, off = n
            n = on if x[j] else off
        y[i] = x[n - 100] if op == ":" else n if op == "=" else x[i] + n if op == "+" else x[i] - n
        if not 0 <= y[i] <= caps[i]:
            return None
    return tuple(y)


def describe(s, rule):
    names = list(s["fields"])

    def term(t):
        i, op, n = t
        if op == "or":
            return "(" + " or ".join(map(term, i)) + ")"
        if isinstance(i, tuple):
            return "+".join(names[j] for j in i) + op + str(n)
        if op == "?":
            j, sign, on, off = n
            return f"{names[i]}{sign}(if {names[j]} then {on} else {off})"
        return names[i] + op + (names[n - 100] if n >= 100 else str(n))

    return (" & ".join(map(term, rule[0])) or "always") + " -> " + ",".join(map(term, rule[1]))


def graph(s, selected, x):
    """Lower the typed subset to existing Graph IR. Bounds reject failed writes."""
    caps, _ = parse(s)
    if len(x) != len(caps) or any(type(v) != int or not 0 <= v <= n for v, n in zip(x, caps)):
        raise ValueError("state")
    actions = []
    for name, (guards, effects) in selected.items():

        def rhs(v):
            return "v" + str(v - 100) if v >= 100 else str(v)

        pre = []
        for i, op, n in guards:
            if op == "or":
                pre.append(
                    " || ".join(f"v{j} {'==' if test == '=' else test} {v}" for j, test, v in i)
                )
                continue
            group = isinstance(i, tuple)
            lhs = " + ".join(f"v{j}" for j in i) if group else f"v{i}"
            pre.append(f"({lhs}) {'==' if op == '=' else op} {str(n) if group else rhs(n)}")
        writes = []
        for i, op, n in effects:
            if op == "?":
                j, sign, on, off = n
                value = f"v{i} {sign} (if v{j} == 1 then {on} else {off})"
            else:
                value = rhs(n) if op in ("=", ":") else f"v{i} {op} {n}"
            pre.extend([f"({value}) >= 0", f"({value}) <= {caps[i]}"])
            writes.append({"target": f"v{i}", "value": value})
        actions.append({"name": name, "pre": pre, "effects": writes})
    return {
        "name": "learned",
        "variables": [
            {"name": f"v{i}", "type": "int", "min": 0, "max": c, "default": x[i]}
            for i, c in enumerate(caps)
        ],
        "actions": actions,
        "invariants": [f"v{i} >= 0 && v{i} <= {c}" for i, c in enumerate(caps)],
    }


def repair(caps, effects, evidence):
    """Only when the initial grammar is exhausted, try unions of two scalar guards."""
    literals = [
        (j, op, v)
        for j, n in enumerate(caps)
        for op in ("=", ">=")
        for v in range(n + 1)
        if v or op == "="
    ][:48]
    candidates = []
    for a, b in itertools.combinations(literals, 2):
        if a[0] == b[0]:
            continue
        rule = ((((a, b), "or", 0),), effects)
        if all(apply(rule, x, caps) == y for x, y in evidence):
            candidates.append(rule)
            if len(candidates) == 128:
                break
    return candidates
