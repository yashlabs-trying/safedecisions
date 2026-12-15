"""Component B: adversarial adapter auditing and deterministic falsification."""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from . import expr as E
from .interaction import GenericEnvironment, InteractionAdapter, Outcome
from .model import ActionRule, LearnedWorldModel


def outcomes_equal(a: Outcome, b: Outcome) -> List[str]:
    tags = []
    if bool(a.accepted) != bool(b.accepted):
        tags.append("acceptance")
    if tuple(a.state) != tuple(b.state):
        tags.append("state")
    if a.reward != b.reward:
        tags.append("reward")
    if bool(a.terminated) != bool(b.terminated):
        tags.append("terminated")
    if tuple(a.invariants) != tuple(b.invariants):
        tags.append("invariants")
    return tags


@dataclass
class AdapterHypothesis:
    name: str
    model: Optional[LearnedWorldModel] = None
    predictor: Optional[Callable[[Tuple[Any, ...], str], Outcome]] = None
    assumptions: List[Dict[str, Any]] = field(default_factory=list)
    applicability_conditions: Dict[str, Any] = field(default_factory=dict)
    status: str = "PROVISIONAL"
    version: str = "v1"
    counterexamples: List[Dict[str, Any]] = field(default_factory=list)
    probe_cost: int = 0
    violating_actions: List[str] = field(default_factory=list)

    def predict(self, state: Tuple[Any, ...], label: str) -> Outcome:
        if self.predictor is not None:
            return self.predictor(state, label)
        assert self.model is not None
        return self.model.step(state, label)

    def reject(self, counterexample: Dict[str, Any]):
        self.status = "REJECTED"
        self.counterexamples.append(counterexample)

    def restrict(self, scope: Dict[str, Any], reason: str):
        self.status = "RESTRICTED"
        self.applicability_conditions.update({"restriction": scope, "reason": reason})


def adapter_from_model(model: LearnedWorldModel, name: str = "adapter", assumptions: Optional[List[Dict[str, Any]]] = None) -> AdapterHypothesis:
    return AdapterHypothesis(name=name, model=model, assumptions=assumptions or [])


def _clone_rule(rule: ActionRule) -> ActionRule:
    return ActionRule(
        label=rule.label,
        precondition=rule.precondition,
        effects=dict(rule.effects),
        evidence_ids=rule.evidence_ids,
        version=rule.version,
        status=rule.status,
        assumptions=rule.assumptions,
        applicability=dict(rule.applicability),
        validation_scope=dict(rule.validation_scope),
        alternatives={k: list(v) for k, v in rule.alternatives.items()},
        id=rule.id,
    )


def corrupt_model(model: LearnedWorldModel, defect: str, action: Optional[str] = None, target: Optional[str] = None) -> LearnedWorldModel:
    """Create an explicitly defective adapter hypothesis for falsification tests."""
    new = copy.deepcopy(model)
    new.compile_python()
    if defect == "remove_precondition":
        labels = [action] if action else list(new.actions)
        for lab in labels:
            r = new.actions[lab]
            r.precondition = E.const(True)
            new.actions[lab] = _clone_rule(r) if False else r
    elif defect == "flip_boolean_effect":
        labels = [action] if action else list(new.actions)
        for lab in labels:
            r = new.actions[lab]
            if target is None:
                if r.effects:
                    target = next(iter(r.effects))
            if target in r.effects:
                r.effects[target] = E.Op("not", r.effects[target])
    elif defect == "wrong_threshold":
        labels = [action] if action else list(new.actions)
        for lab in labels:
            r = new.actions[lab]
            if target in r.effects:
                old = r.effects[target]
                r.effects[target] = E.Op("add", old, E.const(1))
    elif defect == "unsigned_effect":
        labels = [action] if action else list(new.actions)
        for lab in labels:
            r = new.actions[lab]
            r.effects = {}
    new.compile_python()
    new.status = "MANUAL_DEFECTIVE_HYPOTHESIS"
    return new


def _compare_and_record(
    adapter: AdapterHypothesis,
    env: InteractionAdapter,
    state: Tuple[Any, ...],
    path: List[str],
    label: str,
    predicted: Optional[Outcome] = None,
) -> Optional[Dict[str, Any]]:
    env.restore(state)
    actual = env.execute(label)
    if predicted is None:
        predicted = adapter.predict(state, label)
    tags = outcomes_equal(predicted, actual)
    if tags:
        ce = {
            "sequence": list(path) + [label],
            "before": list(state),
            "action": label,
            "tags": tags,
            "predicted": {
                "accepted": predicted.accepted,
                "state": list(predicted.state),
                "reward": predicted.reward,
                "terminated": predicted.terminated,
            },
            "observed": {
                "accepted": actual.accepted,
                "state": list(actual.state),
                "reward": actual.reward,
                "terminated": actual.terminated,
            },
        }
        return ce
    return None


def audit_adapter(
    adapter: AdapterHypothesis,
    environment: GenericEnvironment,
    strategy: str = "hybrid",
    budget: int = 120,
    seed: int = 0,
    max_depth: int = 3,
) -> Dict[str, Any]:
    """Active falsification against a disposable environment.

    Strategies:
      random       - random state/action pairs from discovered states;
      conformance  - bounded short-word conformance testing (W-method inspired);
      info_gain    - balanced action/context coverage;
      hybrid       - targeted assumption probes + info-gain + conformance.
    A run without a counterexample is NEVER proof of universal equivalence; its scope
    is recorded explicitly.
    """
    rng = random.Random(seed)
    ia = InteractionAdapter(environment)
    init = ia.reset()
    labels = ia.available_actions()
    snapshots = {init: ia.snapshot()}
    paths = {init: []}
    seen = {init}
    tried = set()
    probes = 0
    counterexample = None
    t0_actions = ia.counters.actions

    def ensure_state(state):
        if state not in snapshots:
            snapshots[state] = ia.snapshot()
            paths[state] = list(paths.get(state, []))
            seen.add(state)

    def pair(state, label):
        nonlocal probes, counterexample
        if probes >= budget or counterexample is not None:
            return False
        if (state, label) in tried:
            return False
        tried.add((state, label))
        probes += 1
        ce = _compare_and_record(adapter, ia, state, paths[state], label)
        if ce is not None:
            counterexample = ce
            return False
        # Record any newly reached state.
        if ia.state() not in snapshots:
            ensure_state(ia.state())
            paths[ia.state()] = list(paths[state]) + ([label] if ia.state() != state else [])
        return True

    if strategy == "conformance":
        # Enumerate short words from initial; stop at first contradiction.
        def words(depth, prefix):
            nonlocal probes, counterexample
            if counterexample is not None or probes >= budget:
                return
            if depth == 0:
                ia.restore(snapshots[init])
                st = init
                for a in prefix:
                    out = ia.execute(a)
                    probes += 1
                    # Compare each step too.
                    if probes <= budget:
                        pred = adapter.predict(st, a)
                        tags = outcomes_equal(pred, out)
                        if tags:
                            return
                    st = out.state
                    if st not in snapshots:
                        snapshots[st] = ia.snapshot()
                        paths[st] = list(prefix[: prefix.index(a) + 1])
                return
            for label in labels:
                if counterexample is not None or probes >= budget:
                    return
                # Build a path to current prefix state by replaying.
                ia.restore(snapshots[init])
                st = init
                ok = True
                for a in prefix:
                    if probes >= budget:
                        return
                    out = ia.execute(a)
                    probes += 1
                    pred = adapter.predict(st, a)
                    tags = outcomes_equal(pred, out)
                    if tags:
                        counterexample = {
                            "sequence": list(prefix[:prefix.index(a) + 1]),
                            "before": list(st),
                            "action": a,
                            "tags": tags,
                            "predicted": {"accepted": pred.accepted, "state": list(pred.state)},
                            "observed": {"accepted": out.accepted, "state": list(out.state)},
                        }
                        return
                    st = out.state
                    if st not in snapshots:
                        snapshots[st] = ia.snapshot()
                        paths[st] = list(prefix[:prefix.index(a) + 1])
                if st in snapshots and (st, label) not in tried:
                    tried.add((st, label))
                    probes += 1
                    pred = adapter.predict(st, label)
                    ia.restore(snapshots[st])
                    out = ia.execute(label)
                    tags = outcomes_equal(pred, out)
                    if tags:
                        counterexample = {
                            "sequence": list(prefix) + [label],
                            "before": list(st),
                            "action": label,
                            "tags": tags,
                            "predicted": {"accepted": pred.accepted, "state": list(pred.state)},
                            "observed": {"accepted": out.accepted, "state": list(out.state)},
                        }
                        return
                    if out.accepted and out.state not in snapshots:
                        snapshots[out.state] = ia.snapshot()
                        paths[out.state] = list(prefix) + [label]
                words(depth - 1, list(prefix) + [label])
        words(min(max_depth, 2), [])
    elif strategy == "hybrid":
        # Targeted probes first (bounded share of budget): every action from initial,
        # after every other action, and repeated. Then info-gain probes use the rest.
        target_limit = min(budget, max(len(labels) * 2, int(budget * 0.35)))
        for label in labels:
            if counterexample or probes >= target_limit:
                break
            pair(init, label)
        for first in labels:
            if counterexample or probes >= target_limit:
                break
            ia.restore(snapshots[init])
            o1 = ia.execute(first)
            probes += 1
            pred1 = adapter.predict(init, first)
            tags = outcomes_equal(pred1, o1)
            if tags:
                counterexample = {
                    "sequence": [first], "before": list(init), "action": first, "tags": tags,
                    "predicted": {"accepted": pred1.accepted, "state": list(pred1.state)},
                    "observed": {"accepted": o1.accepted, "state": list(o1.state)},
                }
                break
            s1 = o1.state
            if s1 not in snapshots:
                ensure_state(s1)
                paths[s1] = [first]
            for second in labels:
                if counterexample or probes >= target_limit:
                    break
                pair(s1, second)
        # Repeated action sequences for delayed behavior.
        for label in labels:
            if counterexample or probes >= target_limit:
                break
            ia.restore(snapshots[init])
            st = init
            st_path = []
            for _ in range(3):
                if probes >= target_limit:
                    break
                # Compare at current state; execute once and advance.
                if (st, label) not in tried:
                    tried.add((st, label))
                    probes += 1
                    pred = adapter.predict(st, label)
                    ia.restore(snapshots[st])
                    out = ia.execute(label)
                    tags = outcomes_equal(pred, out)
                    if tags:
                        counterexample = {
                            "sequence": st_path + [label],
                            "before": list(st),
                            "action": label,
                            "tags": tags,
                            "predicted": {"accepted": pred.accepted, "state": list(pred.state)},
                            "observed": {"accepted": out.accepted, "state": list(out.state)},
                        }
                        break
                    if out.state not in snapshots:
                        ensure_state(out.state)
                        paths[out.state] = st_path + [label]
                    st_path = paths[out.state]
                    st = out.state
                else:
                    ia.restore(snapshots[st])
                    out = ia.execute(label)
                    probes += 1
                    if out.state not in snapshots:
                        ensure_state(out.state)
                    st_path = paths.get(out.state, st_path + [label])
                    st = out.state
        # Continue with info-gain probing over discovered states.
    if counterexample is None and strategy in ("info_gain", "hybrid", "random"):
        pool = list(snapshots.keys())
        feat = {l: __import__("collections").Counter() for l in labels}
        pairc = {l: __import__("collections").Counter() for l in labels}
        # Populate context counts from discovered paths by replaying briefly (cheap,
        # deterministic and counted as observations only).
        for l in labels:
            for st in pool:
                for i, v in enumerate(st):
                    feat[l][(i, type(v).__name__, v)] += 0
        def key(v):
            return (type(v).__name__, v)

        def ctx_score(l, st):
            s = 0.0
            for i, v in enumerate(st):
                c = feat[l].get((i, key(v)), 0)
                s += 3.0 if c == 0 else 0.5 / (1 + c)
            return s

        iterations = 0
        while probes < budget and counterexample is None and iterations < budget * 8:
            iterations += 1
            before_probes = probes
            if strategy == "random":
                state = rng.choice(pool)
                label = rng.choice(labels)
                pair(state, label)
                if probes == before_probes:
                    # Tried pair in random mode: execute anyway (repetition is valid).
                    ia.restore(snapshots[state])
                    pred = adapter.predict(state, label)
                    out = ia.execute(label)
                    probes += 1
                    tags = outcomes_equal(pred, out)
                    if tags:
                        counterexample = {
                            "sequence": paths.get(state, []) + [label],
                            "before": list(state), "action": label, "tags": tags,
                            "predicted": {"accepted": pred.accepted, "state": list(pred.state)},
                            "observed": {"accepted": out.accepted, "state": list(out.state)},
                        }
                    if out.state not in snapshots:
                        ensure_state(out.state)
                        paths[out.state] = list(paths.get(state, [])) + [label]
                if ia.state() not in pool and ia.state() in snapshots:
                    pool.append(ia.state())
            else:
                avail = [(l, [st for st in pool if (st, l) not in tried]) for l in labels]
                avail = [z for z in avail if z[1]]
                if not avail:
                    break
                # Balance by number of attempts for each label.
                attempt_counts = {}
                for l in labels:
                    attempt_counts[l] = sum(1 for st, a in tried if a == l)
                label, states = min(avail, key=lambda z: (attempt_counts[z[0]], z[0]))
                state = max(states, key=lambda st: (ctx_score(label, st), -pool.index(st)))
                pair(state, label)
                for i, v in enumerate(state):
                    feat[label][(i, key(v))] += 1
                if ia.state() in snapshots and ia.state() not in pool:
                    paths[ia.state()] = list(paths.get(state, [])) + [label]
                    pool.append(ia.state())

    actual_actions = ia.counters.actions - t0_actions
    result = {
        "adapter": adapter.name,
        "strategy": strategy,
        "seed": seed,
        "budget": budget,
        "probes": probes,
        "real_actions": actual_actions,
        "interactions": ia.counters.total(),
        "detected": counterexample is not None,
        "counterexample": counterexample,
        "minimum_counterexample_length": len(counterexample["sequence"]) if counterexample else None,
        "scope": f"states_reached={len(seen)}, actions={len(labels)}, policy={strategy}, budget={budget}",
        "universal_equivalence_proven": False,
    }
    if counterexample is not None:
        adapter.reject(counterexample)
        adapter.probe_cost += probes
    else:
        adapter.status = "PROVISIONAL" if adapter.status != "REJECTED" else adapter.status
        adapter.probe_cost += probes
    return result
