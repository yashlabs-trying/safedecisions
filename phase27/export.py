"""Translate a small closed prediction graph to Phase 17 rules, without bypassing UNKNOWN."""
from phase17 import expr as E
from phase17.model import ActionRule, LearnedWorldModel


def _lookup(values, start=0):
    # Balanced comparisons keep AST depth logarithmic in the reachable states.
    if len(set(values)) == 1:
        return E.Const(values[0])
    mid = len(values) // 2
    return E.If(E.Op("lt", E.Var("node"), E.Const(start + mid)),
                _lookup(values[:mid], start), _lookup(values[mid:], start + mid))


def to_phase17(result, max_states=48):
    """Return a provisional LearnedWorldModel only for a total reachable graph.

    Enumeration checks the learned transition function, never the real environment.
    A disagreement or state cap aborts the entire export. The model is for simulation.
    """
    if result.model is None:
        raise ValueError(result.reason)
    if not 1 <= max_states <= 48:
        raise ValueError("max_states must be in 1..48")
    model = result.model
    states = [model.initial]
    ids = {model.initial: 0}
    table = {label: [] for label in model.labels}
    for state in states:
        for label in model.labels:
            prediction = result.gate.predict(state, label)
            if not prediction.emitted:
                raise ValueError(prediction.reason)
            nxt = prediction.state
            if nxt not in ids:
                if len(states) == max_states:
                    raise ValueError("reachable_state_limit")
                ids[nxt] = len(states)
                states.append(nxt)
            table[label].append((nxt[0], ids[nxt]))

    actions = {}
    for label, rows in table.items():
        actions[label] = ActionRule(
            label, E.Const(True),
            effects={"obs": _lookup([x for x, _ in rows]),
                     "node": _lookup([i for _, i in rows])},
            evidence_ids=tuple(r.id for r in result.evidence.query(action=label)),
            version="phase27", status="PROVISIONAL",
        )
    compiled = LearnedWorldModel(
        name="phase27_candidate", env_id=result.evidence.environment,
        var_names=["obs", "node"], var_types={"obs": "int", "node": "int"},
        initial=(model.initial[0], 0), derived_rules={}, derived_order=[],
        actions=actions, reward_expr=None, termination_expr=None, invariant_exprs=[],
        evidence_ids=tuple(r.id for r in result.evidence.records),
        version="phase27", status="PROVISIONAL",
        metadata={"reachable_states": len(states), "scope": "prediction_only"},
    )
    compiled.compile_python()
    for label, rows in table.items():
        for i, expected in enumerate(rows):
            out = compiled.step((states[i][0], i), label)
            if not out.accepted or out.error or out.state != expected:
                raise ValueError("translation_mismatch")
    return compiled
