"""Opt-in black-box discovery. No evaluation labels, rewards or hidden state enter search."""
from dataclasses import dataclass, field
from typing import Optional

from phase17.evidence import EvidenceStore
from phase17.interaction import GenericEnvironment, Outcome
from phase20.mechanisms import GatePrediction

from .committee import search, unanimous
from .rules import evaluate
from .tree import Tree, sharp


class Unsupported(Exception):
    """Observed evidence falls outside the deterministic scalar contract."""


def _scalar(env, handle):
    values = tuple(env.observe_state(handle))
    if len(values) != 1 or type(values[0]) is not int or not (0 <= values[0] < 2**53):
        raise Unsupported("unsupported_observation")
    return values[0]


@dataclass(frozen=True)
class PredictionModel:
    """The first state element is observable. The second is model-local memory."""
    labels: tuple
    initial: tuple
    descriptor: object
    transition: object = field(repr=False)
    status: str = "PROVISIONAL"

    def step(self, state, label):
        if label not in self.labels:
            return Outcome(tuple(state), False, error="unknown_action")
        if len(state) != 2:
            return Outcome(tuple(state), False, error="invalid_state")
        predicted = self.transition(state[1], self.labels.index(label))
        if predicted is None:
            return Outcome(tuple(state), False, error="candidate_disagreement")
        memory, value = predicted
        if type(value) is not int or not (0 <= value < 2**53):
            return Outcome(tuple(state), False, error="unsupported_prediction")
        return Outcome((value, memory), True, reward=0)

    def to_rule_json(self):
        return {"status": self.status, "variables": ["observation", "memory"],
                "labels": list(self.labels), "actions": self.descriptor}


@dataclass
class Discovery:
    model: Optional[PredictionModel]
    evidence: EvidenceStore
    metrics: dict
    reason: str = ""

    @property
    def gate(self):
        return self

    @property
    def status(self):
        return self.model.status if self.model else "UNKNOWN"

    def predict(self, state, label):
        if self.model is None:
            return GatePrediction(False, reason=self.reason)
        out = self.model.step(state, label)
        if out.error:
            return GatePrediction(False, reason=out.error)
        return GatePrediction(True, state=out.state, accepted=True, reward=0,
                              reason="provisional")

    def rollout(self, labels):
        """Yield only the supported prefix. Consumers must stop on UNKNOWN."""
        if self.model is None:
            return
        state = self.model.initial
        for label in labels:
            result = self.predict(state, label)
            if not result.emitted:
                return
            state = result.state
            yield state[0]


def construct_phase27(env: GenericEnvironment, env_id: str, *, family="mixed",
                      strict=True, active=True, action_budget=100):
    """Learn from an isolated, deterministic, branchable four-action environment.

    Explicit family selection replaces the experimental automatic router.
    Strict checks are relative to the candidates found. No result constitutes SAFE.
    """
    if family not in ("mixed", "efsm", "register", "finite"):
        raise ValueError("unknown discovery family")
    if type(action_budget) is not int or not 0 <= action_budget <= 100:
        raise ValueError("action_budget must be an integer from 0 to 100")
    store = EvidenceStore(env_id, version="phase27")
    stats = dict(family=family, actions=0, strict=strict, active=active, parents=[])
    labels = tuple(env.labels())
    if len(labels) != 4 or not all(type(x) is str and x for x in labels) or len(set(labels)) != 4:
        return Discovery(None, store, stats, "unsupported_labels")
    if any(not env.capabilities.get(x) for x in ("snapshot", "restore")):
        return Discovery(None, store, stats, "snapshots_required")
    if not action_budget or (family != "finite" and action_budget < 83):
        return Discovery(None, store, stats, "insufficient_budget")

    def check(handle):
        y = _scalar(env, handle)
        if env.reward(handle) != 0 or env.terminated(handle) or tuple(env.invariants(handle)):
            raise Unsupported("unsupported_feedback")
        return y

    def query(parent, action):
        # Handles remain opaque. Persist observable evidence and branch ancestry only.
        label = labels[action]
        stats["actions"] += 1
        handle, accepted = env.try_step(handles[parent], label)
        if not accepted:
            raise Unsupported("rejected_action")
        y = check(handle)
        dependencies = () if parent == 0 else (store.records[parent - 1].id,)
        store.add(label, (observations[parent],), (y,), True, reward=0,
                  dependencies=dependencies, source="phase27")
        stats["parents"].append(parent)
        handles.append(handle)
        observations.append(y)
        return y

    try:
        handles = [env.initial()]
        initial = check(handles[0])
        observations = [initial]
        store.set_initial((initial,))
        tree = Tree(initial, query, action_budget)
        tree.info = stats
        if family == "finite":
            model = sharp(tree, adaptive=active)
            candidates = (model,) if model and evaluate(model, tree) is not None else ()
        else:
            candidates = search(tree, family, active)
    except Unsupported as exc:
        return Discovery(None, store, stats, str(exc))
    stats["survivors"] = len(candidates)
    if strict and stats.get("truncated"):
        return Discovery(None, store, stats, "search_truncated")
    if not candidates:
        return Discovery(None, store, stats, "no_surviving_rule")
    selected = unanimous(candidates) if strict and len(candidates) > 1 else candidates[0]
    memory, step, descriptor = selected
    return Discovery(PredictionModel(labels, (initial, memory), descriptor, step), store, stats)
