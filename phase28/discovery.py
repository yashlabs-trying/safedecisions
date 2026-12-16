"""Opt-in Phase 28 entry point with Phase 27 evidence and prediction semantics."""
from dataclasses import dataclass, field

from phase17.evidence import EvidenceStore
from phase17.interaction import GenericEnvironment
from phase27.committee import unanimous
from phase27.discovery import Discovery, PredictionModel, Unsupported, _scalar
from phase27.tree import Tree, Empty

from . import search


@dataclass
class Result(Discovery):
    # Descriptions are diagnostics. The gate is the only prediction interface.
    candidates: tuple = field(default=(), repr=False)


def construct_phase28(env: GenericEnvironment, env_id: str, *, mode="replay",
                      strict=True, action_budget=100) -> Result:
    """Learn provisional rules from isolated deterministic snapshots.

    Replay preserves Phase 27 candidates. Active changes the experiments.
    The upper limit also bounds the native search buffers.
    """
    if mode not in ("replay", "active"):
        raise ValueError("mode must be replay or active")
    if type(action_budget) is not int or not 0 <= action_budget <= 100:
        raise ValueError("action_budget must be an integer from 0 to 100")
    if type(strict) is not bool:
        raise ValueError("strict must be a boolean")

    store = EvidenceStore(env_id, version="phase28")
    stats = dict(mode=mode, actions=0, strict=strict, parents=[])

    def refuse(reason):
        return Result(None, store, stats, reason)

    if action_budget < 83:
        return refuse("insufficient_budget")
    labels = tuple(env.labels())
    if len(labels) != 4 or not all(type(x) is str and x for x in labels) or len(set(labels)) != 4:
        return refuse("unsupported_labels")
    if not all(env.capabilities.get(x) for x in ("snapshot", "restore")):
        return refuse("snapshots_required")

    def observe(handle):
        value = _scalar(env, handle)
        if env.reward(handle) != 0 or env.terminated(handle) or tuple(env.invariants(handle)):
            raise Unsupported("unsupported_feedback")
        return value

    def query(parent, action):
        label = labels[action]
        stats["actions"] += 1
        handle, accepted = env.try_step(handles[parent], label)
        if not accepted:
            raise Unsupported("rejected_action")
        value = observe(handle)
        dependencies = () if parent == 0 else (store.records[parent-1].id,)
        store.add(label, (observations[parent],), (value,), True, reward=0,
                  dependencies=dependencies, source="phase28")
        stats["parents"].append(parent)
        handles.append(handle)
        observations.append(value)
        return value

    try:
        handles = [env.initial()]
        initial = observe(handles[0])
        observations = [initial]
        store.set_initial((initial,))
        tree = Tree(initial, query, action_budget)
        tree.info = stats
        pool = search.replay(tree) if mode == "replay" else search.active(tree)
    except Unsupported as exc:
        return refuse(str(exc))
    except Empty:
        return refuse("budget_exhausted")

    stats["survivors"] = len(pool)
    if strict and (stats.get("truncated") or stats.get("incomplete")):
        return refuse("search_truncated")
    if not pool:
        return refuse("no_surviving_rule")
    memory, step, desc = unanimous(pool) if strict and len(pool) > 1 else pool[0]
    model = PredictionModel(labels, (initial, memory), desc, step)
    return Result(model, store, stats, candidates=tuple(m[2] for m in pool))
