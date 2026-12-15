"""Incremental partial-model construction and latent-state discovery (Phase 21).

Configurations implemented here:
- C: incremental partial-model construction (Configuration B-style falsification,
     per-action partial model updates; no latent-state generation).
- D: C + contradiction-driven latent-state hypothesis generation and targeted tests.
- E: D + information-gain experiment selection.

A and B are delegated to the frozen Phase 20 implementation (Phase17 baseline and
aggressive falsification respectively).
"""

from __future__ import annotations

import copy
import math
import random
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from phase17 import expr as E
from phase17.learner import infer_types, synthesize_expression
from phase17.model import ActionRule, LearnedWorldModel, UnknownModel

from phase20.mechanisms import GatedModel

from .hypotheses import LatentHypothesis, generate_hypotheses
from .worlds import BenchmarkWorld, ObservedAdapter


@dataclass
class Node:
    id: int
    obs: Tuple[Any, ...]
    history: Tuple[str, ...]
    snapshot: Any
    parent_id: Optional[int]
    incoming_action: Optional[str]
    accepted_incoming: bool


@dataclass
class Transition:
    node_id: int
    child_id: int
    before_obs: Tuple[Any, ...]
    action: str
    after_obs: Tuple[Any, ...]
    accepted: bool
    reward: Any
    terminated: bool
    invariants: Tuple[bool, ...]
    step_index: int
    source: str


@dataclass
class Candidate:
    hyp: LatentHypothesis
    model: LearnedWorldModel
    statuses: Dict[str, str]
    reasons: Dict[str, str]
    node_latents: Dict[int, Tuple[Any, ...]]
    attempt_index: int
    generated_at_action: int
    hyp_index: int = -1


def _types_for(initial: Tuple[Any, ...], transitions: List[Transition], n: int) -> Optional[Dict[str, str]]:
    names = [f"v{i}" for i in range(n)]
    types = {}
    for i, name in enumerate(names):
        vals = [initial[i]]
        for t in transitions:
            if i < len(t.before_obs):
                vals.append(t.before_obs[i])
            if i < len(t.after_obs):
                vals.append(t.after_obs[i])
        ty = infer_types(vals)
        if ty is None:
            return None
        types[name] = ty
    return types


def _env(var_names: Sequence[str], state: Sequence[Any]) -> Dict[str, Any]:
    return {n: state[i] for i, n in enumerate(var_names)}


def _outcome_same(out: Any, accepted: bool, state_obs: Tuple[Any, ...], reward: Any,
                  terminated: bool, invariants: Tuple[bool, ...]) -> bool:
    if bool(out.accepted) != bool(accepted):
        return False
    if tuple(out.state) != tuple(state_obs):
        return False
    if out.reward != reward:
        return False
    if bool(out.terminated) != bool(terminated):
        return False
    if tuple(bool(x) for x in out.invariants) != tuple(bool(x) for x in invariants):
        return False
    return True


def _fast_bool_expr(var_names, var_types, examples):
    """Small exact boolean expression finder for latent-candidate preconditions.

    Covers constants, one/two-literal conjunctions and disjunctions, and a small
    DNF over conjunctions. Returns None when no simple expression is exact.
    """
    if not examples:
        return None
    ys = [bool(y) for _, y in examples]
    if all(ys):
        return E.const(True)
    if not any(ys):
        return E.const(False)
    n = len(ys)
    full = (1 << n) - 1
    pos = 0
    for i, y in enumerate(ys):
        if y:
            pos |= 1 << i
    neg = full ^ pos
    # deduplicate examples by feature signature to keep masks small
    uniq = []
    seen = set()
    for env, y in examples:
        key = tuple(env.get(nm) for nm in var_names)
        if key in seen:
            # inconsistency would make exactness impossible; detected by caller synth
            continue
        seen.add(key)
        uniq.append((env, y))
    if len(uniq) != n:
        # If duplicate features have differing targets, no visible expression works.
        # Build a mapping to detect that case; otherwise use uniq examples.
        d = {}
        for env, y in examples:
            key = tuple(env.get(nm) for nm in var_names)
            if key in d and d[key] != bool(y):
                return None
            d[key] = bool(y)
        examples = uniq
        ys = [bool(y) for _, y in examples]
        n = len(ys)
        full = (1 << n) - 1
        pos = 0
        for i, y in enumerate(ys):
            if y:
                pos |= 1 << i
        neg = full ^ pos
    envs = [e for e, _ in examples]

    def eval_lit(expr):
        fn = E.compile_py(expr)
        mask = 0
        for i, e in enumerate(envs):
            try:
                if bool(fn(e)):
                    mask |= 1 << i
            except Exception:
                return None
        return mask

    lits = []
    seen_masks = {}
    def add_lit(expr):
        m = eval_lit(expr)
        if m is None or m == 0 or m == full:
            return
        key = (E.render(expr))
        if key in seen_masks:
            return
        seen_masks[key] = m
        lits.append((expr, m))

    for nm in var_names:
        ty = var_types.get(nm)
        if ty == "bool":
            add_lit(E.Var(nm))
            add_lit(E.Op("not", E.Var(nm)))
        elif ty in ("int", "real"):
            vals = set([0, 1, 2, 3, 4, 5])
            for e in envs:
                v = e.get(nm)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    vals.add(v)
            for c in sorted(vals)[:24]:
                for op in ("eq", "ne", "lt", "le", "gt", "ge"):
                    add_lit(E.Op(op, E.Var(nm), E.const(c)))
    # single literal
    for ex, m in lits:
        if m == pos:
            return ex
    # pair conjunction/disjunction
    for i in range(len(lits)):
        e1, m1 = lits[i]
        for j in range(i + 1, len(lits)):
            e2, m2 = lits[j]
            if (m1 & m2) == pos:
                return E.Op("and", e1, e2)
            if (m1 | m2) == pos:
                return E.Op("or", e1, e2)
    # DNF over conjunctions of up to two literals
    terms = []
    for i, (e1, m1) in enumerate(lits):
        if not (m1 & neg):
            terms.append((e1, m1))
        for j in range(i + 1, len(lits)):
            e2, m2 = lits[j]
            m = m1 & m2
            if m and not (m & neg):
                terms.append((E.Op("and", e1, e2), m))
    # dedup by mask keeping shortest
    by_mask = {}
    for ex, m in terms:
        if m not in by_mask or E.size(ex) < E.size(by_mask[m]):
            by_mask[m] = ex
    terms = list(by_mask.items())
    for i in range(len(terms)):
        m1, e1 = terms[i]
        if m1 == pos:
            return e1
        for j in range(i + 1, len(terms)):
            m2, e2 = terms[j]
            if (m1 | m2) == pos:
                return E.Op("or", e1, e2)
    return None


def _assemble_model(env_id: str, var_names: List[str], var_types: Dict[str, str],
                    initial: Tuple[Any, ...], actions: Dict[str, ActionRule],
                    status: str = "SUPPORTED_WITHIN_SCOPE",
                    unresolved: Optional[List[str]] = None,
                    metadata: Optional[Dict[str, Any]] = None) -> LearnedWorldModel:
    model = LearnedWorldModel(
        name=f"phase21_{env_id}",
        env_id=env_id,
        var_names=list(var_names),
        var_types=dict(var_types),
        initial=tuple(initial),
        derived_rules={},
        derived_order=[],
        actions=dict(actions),
        reward_expr=E.const(0),
        termination_expr=E.const(False),
        invariant_exprs=[],
        status=status,
        unresolved=list(unresolved or []),
        metadata=dict(metadata or {}),
    )
    model.compile_python()
    return model


def _fit_action_visible(label: str, trans: List[Transition], var_names: List[str],
                        var_types: Dict[str, str], n_obs: int, max_depth: int = 4):
    recs = [t for t in trans if t.action == label]
    if not recs:
        return None, False, "no_observations"
    pre_ex = [(_env(var_names, t.before_obs), bool(t.accepted)) for t in recs]
    fit = synthesize_expression(var_names, var_types, pre_ex, "bool", max_depth=max_depth, max_candidates=1)
    if not fit.fitted:
        return None, False, f"precondition:{fit.reason}"
    pre = fit.expr
    effects: Dict[str, Any] = {}
    ok = True
    reason = None
    accepted = [t for t in recs if t.accepted]
    for i, name in enumerate(var_names):
        changed = any(t.after_obs[i] != t.before_obs[i] for t in accepted)
        if not changed:
            continue
        ex = [(_env(var_names, t.before_obs), t.after_obs[i]) for t in accepted]
        ef = synthesize_expression(var_names, var_types, ex, var_types[name],
                                   max_depth=max_depth, max_candidates=1)
        if not ef.fitted:
            ok = False
            reason = f"effect:{label}:{name}:{ef.reason}"
            continue
        effects[name] = ef.expr
    accepted_n = len(accepted)
    rule = ActionRule(
        label=label, precondition=pre, effects=effects,
        status="SUPPORTED_WITHIN_SCOPE" if ok else "UNKNOWN",
        applicability={"observed_states": len({t.before_obs for t in recs})},
        validation_scope={"evidence_records": len(recs), "accepted": accepted_n},
    )
    return rule, ok, reason


def _node_latents(hyp: LatentHypothesis, nodes: List[Node], obs_names: List[str]):
    """Compute hypothesis latent state for every node along the real history tree."""
    fns = hyp.update_fns()
    lat: Dict[int, Tuple[Any, ...]] = {}
    by_id = {n.id: n for n in nodes}
    for node in nodes:
        if node.parent_id is None:
            lat[node.id] = tuple(hyp.initial)
        else:
            parent = by_id[node.parent_id]
            prev = lat[parent.id]
            if node.accepted_incoming and node.incoming_action is not None:
                lat[node.id] = hyp.apply(prev, node.incoming_action, parent.obs, obs_names, fns)
            else:
                lat[node.id] = prev
    return lat


def _hypothesis_consistent(hyp: LatentHypothesis, nodes: List[Node], transitions: List[Transition],
                           obs_names: List[str]):
    lat = _node_latents(hyp, nodes, obs_names)
    seen: Dict[Tuple[Any, ...], Tuple[Any, ...]] = {}
    for t in transitions:
        before_lat = lat[t.node_id]
        key = (t.before_obs, before_lat, t.action)
        outcome = (bool(t.accepted), t.after_obs, t.reward, bool(t.terminated), t.invariants)
        if key in seen and seen[key] != outcome:
            return None, "conflicting_outcomes_for_same_observed_and_latent_state_action"
        seen[key] = outcome
    return lat, None


def fit_latent_candidate(hyp: LatentHypothesis, nodes: List[Node], transitions: List[Transition],
                         labels: List[str], initial_obs: Tuple[Any, ...], env_id: str,
                         max_depth: int = 4, precomputed_lat=None):
    n_obs = len(initial_obs)
    obs_names = [f"v{i}" for i in range(n_obs)]
    obs_types = _types_for(initial_obs, transitions, n_obs)
    if obs_types is None:
        return None, "unsupported_observation_type"
    lat = precomputed_lat
    if lat is None:
        lat, reason = _hypothesis_consistent(hyp, nodes, transitions, obs_names)
        if lat is None:
            return None, reason
    all_names = obs_names + list(hyp.var_names)
    all_types = dict(obs_types)
    all_types.update(hyp.var_types)
    initial_full = tuple(initial_obs) + tuple(hyp.initial)
    node_by_id = {n.id: n for n in nodes}
    # Build augmented examples for each action.
    actions: Dict[str, ActionRule] = {}
    statuses: Dict[str, str] = {}
    reasons: Dict[str, str] = {}
    unresolved: List[str] = []
    for label in labels:
        recs = [t for t in transitions if t.action == label]
        if not recs:
            # unknown action behavior; include a permissive rule for candidate prediction
            upd = hyp.updates.get(label, tuple(E.Var(n) for n in hyp.var_names))
            effects = {n: upd[i] for i, n in enumerate(hyp.var_names)
                       if E.render(upd[i]) != E.render(E.Var(n))}
            actions[label] = ActionRule(label=label, precondition=E.const(True),
                                        effects=effects, status="UNKNOWN")
            statuses[label] = "INSUFFICIENT"
            reasons[label] = "no_observations_for_action"
            continue
        pre_ex = []
        pre_seen = set()
        accepted_recs = []
        accepted_aug_seen = set()
        for t in recs:
            bfull = tuple(t.before_obs) + tuple(lat[t.node_id])
            key = (bfull, bool(t.accepted))
            if key not in pre_seen:
                pre_seen.add(key)
                pre_ex.append((_env(all_names, bfull), bool(t.accepted)))
            if t.accepted:
                akey = bfull + (t.after_obs,)
                if akey not in accepted_aug_seen:
                    accepted_aug_seen.add(akey)
                    accepted_recs.append((t, bfull))
        pre_expr = _fast_bool_expr(all_names, all_types, pre_ex)
        if pre_expr is None:
            # Candidate preconditions outside the simple literal/conjunction/DNF
            # class are rejected without the expensive general tree synthesis.
            return None, f"precondition_fit_failed:{label}:outside_simple_boolean_class"
        effects: Dict[str, Any] = {}
        # Explicit latent update expressions from the hypothesis.
        upd = hyp.updates.get(label, tuple(E.Var(n) for n in hyp.var_names))
        for i, hn in enumerate(hyp.var_names):
            if E.render(upd[i]) != E.render(E.Var(hn)):
                effects[hn] = upd[i]
        # Synthesize observed effects over visible + latent state.
        for i, name in enumerate(obs_names):
            changed = any(t.after_obs[i] != t.before_obs[i] for t, _ in accepted_recs)
            if not changed:
                continue
            ex = []
            ex_seen = set()
            for t, bfull in accepted_recs:
                key = (bfull, t.after_obs[i])
                if key in ex_seen:
                    continue
                ex_seen.add(key)
                ex.append((_env(all_names, bfull), t.after_obs[i]))
            ef = synthesize_expression(all_names, all_types, ex, obs_types[name],
                                       max_depth=max_depth, max_candidates=1)
            if not ef.fitted:
                return None, f"effect_fit_failed:{label}:{name}:{ef.reason}"
            effects[name] = ef.expr
        rule = ActionRule(label=label, precondition=pre_expr, effects=effects,
                          status="SUPPORTED_WITHIN_SCOPE",
                          applicability={"observed_states": len({t.before_obs for t in recs})},
                          validation_scope={"evidence_records": len(recs),
                                            "accepted": len(accepted_recs)})
        actions[label] = rule
        statuses[label] = "SURVIVED"
        reasons[label] = "consistent_with_observed_evidence"
    model = _assemble_model(env_id, all_names, all_types, initial_full, actions,
                            status="SUPPORTED_WITHIN_SCOPE" if all(s == "SURVIVED" for s in statuses.values()) else "UNKNOWN",
                            unresolved=unresolved,
                            metadata={"latent_vars": list(hyp.var_names),
                                      "hypothesis": hyp.name, "hypothesis_params": hyp.params})
    # Verify exact fit on every observed transition (visible + latent state).
    for t in transitions:
        bfull = tuple(t.before_obs) + tuple(lat[t.node_id])
        afull = tuple(t.after_obs) + tuple(lat[t.child_id])
        try:
            out = model.step(bfull, t.action)
        except Exception as exc:
            return None, f"model_step_exception:{type(exc).__name__}:{exc}"
        if not _outcome_same(out, t.accepted, afull, t.reward, t.terminated, t.invariants):
            return None, "model_does_not_fit_augmented_evidence"
    return (model, statuses, reasons, lat), None


def _model_signature_sequence(model: Any, initial_full: Tuple[Any, ...], seq: Sequence[str],
                              n_obs: int) -> Tuple[Any, ...]:
    state = tuple(initial_full)
    sig = []
    for label in seq:
        try:
            out = model.step(state, label)
        except Exception:
            return tuple(sig) + ("ERROR",)
        sig.append((bool(out.accepted), tuple(out.state[:n_obs]), out.reward,
                    bool(out.terminated), tuple(out.invariants)))
        state = tuple(out.state)
    return tuple(sig)


def _entropy(counts: Sequence[int], total: int) -> float:
    if total <= 0:
        return 0.0
    h = 0.0
    for c in counts:
        if c:
            p = c / total
            h -= p * math.log2(p)
    return h


def _probe_sequences(labels: List[str], max_len: int = 4) -> List[Tuple[str, ...]]:
    n = len(labels)
    seqs: List[Tuple[str, ...]] = []
    seen = set()

    def add(s):
        s = tuple(s)
        if s and len(s) <= max_len and s not in seen:
            seen.add(s)
            seqs.append(s)

    # 1. singles and ordered pairs (minimal diverse histories)
    for a in labels:
        add([a])
    for a in labels:
        for b in labels:
            add([a, b])
    # 2. distinct-action triples (test reset/order/hidden dependencies)
    if n >= 3:
        for a in labels:
            for b in labels:
                if b == a:
                    continue
                for c in labels:
                    if c in (a, b):
                        continue
                    add([a, b, c])
    # 3. pair-pattern triples and repeated actions of length 3
    for a in labels:
        for b in labels:
            if a == b:
                continue
            add([a, a, b])
            add([a, b, a])
            add([a, b, b])
    for a in labels:
        add([a, a, a])
    # 4. repeated length-4 and 3-action mixed patterns
    for a in labels:
        for b in labels:
            if a == b:
                continue
            add([a, a, a, b])
            add([a, a, b, a])
            add([a, b, a, a])
            add([a, a, b, b])
            add([a, b, a, b])
            add([a, b, b, a])
            add([a, b, b, b])
        add([a] * 4)
    if n >= 3:
        for a in labels:
            for b in labels:
                if b == a:
                    continue
                for c in labels:
                    if c in (a, b):
                        continue
                    add([a, b, b, c])
                    add([a, b, c, c])
                    add([a, a, b, c])
                    add([a, b, c, a])
    # 5. deterministic mixed random sequences
    rng = random.Random(211 + n * 17)
    for _ in range(48):
        L = rng.randint(2, max_len)
        add([rng.choice(labels) for _ in range(L)])
    return seqs


def _debruijn(labels: List[str], order: int = 4) -> List[str]:
    """De Bruijn sequence over labels: every length-order word appears once."""
    k = len(labels)
    if k == 0:
        return []
    a = [0] * (k * order)
    seq: List[int] = []

    def db(t, p):
        if t > order:
            if order % p == 0:
                seq.extend(a[1:p + 1])
        else:
            a[t] = a[t - p]
            db(t + 1, p)
            for j in range(a[t - p] + 1, k):
                a[t] = j
                db(t + 1, t)

    db(1, 1)
    out = [labels[i] for i in seq]
    if out and order > 1:
        out = out + out[: order - 1]
    return out


def _exploration_schedule(labels: List[str], length: int, seed: int) -> List[str]:
    """Deterministic varied action stream: blocks, repeats and random sequences."""
    rng = random.Random(seed * 7717 + 19)
    out: List[str] = []
    while len(out) < length:
        perm = list(labels)
        rng.shuffle(perm)
        out.extend(perm)  # sweep
        for a in perm:
            out.extend([a] * rng.choice([2, 3, 4]))
        for _ in range(3):
            perm2 = list(labels)
            rng.shuffle(perm2)
            out.extend(perm2)
        if len(labels) >= 2:
            a, b = rng.sample(labels, 2)
            out.extend([a, a, b, b, a, b, b, a])
        for _ in range(8):
            out.append(rng.choice(labels))
    return out[:length]


def _artifact_world(config: str, world: BenchmarkWorld, env_id: str, budget: int, seed: int):
    """Configurations A/B call the frozen Phase20 implementation."""
    from phase20.mechanisms import run_construction
    return run_construction(config, env_id, world, budget, seed=seed)


@dataclass
class Phase21Result:
    config: str
    env_id: str
    budget: int
    model: Any
    gate: Any
    rule_status: Dict[str, str]
    rule_reasons: Dict[str, str]
    model_status: str
    unresolved: List[str]
    discovery_wall_seconds: float
    discovery_cpu_seconds: float
    counters: Dict[str, int]
    metrics: Dict[str, Any]
    hypotheses: List[Dict[str, Any]] = field(default_factory=list)
    contradiction_trace: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None
    frozen_phase20: bool = False


class IncrementalConstructor:
    def __init__(self, world: BenchmarkWorld, config: str, env_id: str, budget: int, seed: int = 2026):
        self.world = world
        self.config = config
        self.env_id = env_id
        self.budget = int(budget)
        self.seed = int(seed)
        self.adapter = ObservedAdapter(world)
        self.labels: List[str] = []
        self.nodes: List[Node] = []
        self.transitions: List[Transition] = []
        self.root_id = 0
        self.current_node_id = 0
        self.obs_names: List[str] = []
        self.obs_types: Dict[str, str] = {}
        self.n_obs = 0
        self.initial_obs: Tuple[Any, ...] = ()
        self.latent_enabled = config in ("D", "E")
        self.info_guided = config == "E"

        # working model
        self.action_rules: Dict[str, ActionRule] = {}
        self.rule_statuses: Dict[str, str] = {}
        self.rule_reasons: Dict[str, str] = {}
        self.model: Any = None
        self.gate: Any = None
        self.visible_model: Any = None
        self.node_latents: Dict[int, Tuple[Any, ...]] = {}
        self.latent_adopted = False
        self.adopted_hyp: Optional[LatentHypothesis] = None
        self.adopted_attempt: Optional[Candidate] = None

        # hypothesis search / experiments
        self.all_hypotheses: Optional[List[LatentHypothesis]] = None
        self.hypotheses_evaluated = False
        self.candidate_pool: List[Candidate] = []
        self.deferred_consistent: List[Tuple[LatentHypothesis, Any, int]] = []
        self.hypothesis_attempts: List[Dict[str, Any]] = []
        self.attempts_by_hyp_index: Dict[int, int] = {}
        self.eliminated_hyp_indices: set = set()
        self.executed_sequences: set = set()
        self.sequence_cache: List[Tuple[str, ...]] = []
        self.hypothesis_search_exhausted = False

        # metrics
        self.construction_revisions = 0
        self.candidate_model_constructions = 0
        self.targeted_experiments = 0
        self.total_sequence_runs = 0
        self.counterexamples = 0
        self.contradiction_trace: List[Dict[str, Any]] = []
        self.first_contradiction_action: Optional[int] = None
        self.need_state_action: Optional[int] = None
        self.first_hypothesis_action: Optional[int] = None
        self.first_consistent_hypothesis_action: Optional[int] = None
        self.first_validated_action: Optional[int] = None
        self.same_context_outcomes: Dict[Tuple[Any, ...], Tuple[Any, ...]] = {}
        self.rollbacks = 0
        self.validation_failures = 0
        self.failure_stage: Optional[str] = None
        self.validated_final = False
        self._last_explore_action: Optional[str] = None
        self._schedule: List[str] = []
        self._schedule_pos = 0
        self._last_dirty_refit_at = 0
        self._explore_seq_index = 0
        self._explore_seq: Optional[Tuple[str, ...]] = None
        self._explore_seq_pos = 0
        self.observed_histories: set = set()
        self._walk_actions: List[str] = []
        self._walk_pos = 0

    # ---------------- basic interaction / data --------------------------------
    def actions_used(self):
        return int(self.adapter.counters.actions)

    def remaining(self):
        return max(0, self.budget - self.actions_used())

    def _init(self):
        obs = self.adapter.reset()
        self.initial_obs = tuple(obs)
        self.n_obs = len(obs)
        self.obs_names = [f"v{i}" for i in range(self.n_obs)]
        self.labels = list(self.adapter.available_actions())
        snap = self.adapter.snapshot()
        root = Node(0, self.initial_obs, (), snap, None, None, False)
        self.nodes = [root]
        self.current_node_id = 0
        self._schedule = _exploration_schedule(self.labels, self.budget * 3 + 64, self.seed)
        self._schedule_pos = 0
        order = 4 if len(self.labels) <= 3 else (4 if self.budget >= 300 else 3)
        self._walk_actions = _debruijn(self.labels, order=order)
        self._walk_pos = 0
        self.observed_histories.add(())
        self.sequence_cache = _probe_sequences(self.labels, max_len=4)

    def _execute_action_from_node(self, node_id: int, label: str, source: str) -> Transition:
        if self.remaining() <= 0:
            raise RuntimeError("budget exceeded")
        node = self.nodes[node_id]
        self.adapter.restore(node.snapshot)
        before = tuple(node.obs)
        out = self.adapter.execute(label)
        child = Node(
            id=len(self.nodes),
            obs=tuple(out.state),
            history=node.history + (label,),
            snapshot=self.adapter.snapshot(),
            parent_id=node.id,
            incoming_action=label,
            accepted_incoming=bool(out.accepted),
        )
        self.nodes.append(child)
        self.observed_histories.add(tuple(child.history))
        t = Transition(
            node_id=node.id, child_id=child.id,
            before_obs=before, action=label, after_obs=tuple(out.state),
            accepted=bool(out.accepted), reward=out.reward,
            terminated=bool(out.terminated),
            invariants=tuple(bool(x) for x in out.invariants),
            step_index=self.actions_used(), source=source,
        )
        self.transitions.append(t)
        # update latent estimate for the new node if active hypothesis exists
        if self.latent_adopted and self.adopted_hyp is not None:
            prev = self.node_latents.get(node.id, tuple(self.adopted_hyp.initial))
            if child.accepted_incoming:
                fns = self.adopted_hyp.update_fns()
                self.node_latents[child.id] = self.adopted_hyp.apply(prev, label, before,
                                                                     self.obs_names, fns)
            else:
                self.node_latents[child.id] = prev
        elif self.adopted_hyp is not None:
            prev = self.node_latents.get(node.id, tuple(self.adopted_hyp.initial))
            if child.accepted_incoming:
                fns = self.adopted_hyp.update_fns()
                self.node_latents[child.id] = self.adopted_hyp.apply(prev, label, before,
                                                                     self.obs_names, fns)
            else:
                self.node_latents[child.id] = prev
        return t

    def _actual_full_state_node(self, node_id: int):
        if self.latent_adopted and self.adopted_hyp is not None:
            return tuple(self.nodes[node_id].obs) + tuple(
                self.node_latents.get(node_id, tuple(self.adopted_hyp.initial)))
        return tuple(self.nodes[node_id].obs)

    def _predict_node(self, node_id: int, label: str):
        if self.gate is None or self.model is None:
            return None
        ok, _ = self.gate.available(label)
        if not ok:
            return None
        state = self._actual_full_state_node(node_id)
        try:
            p = self.gate.predict(state, label)
        except Exception:
            return None
        if not p.emitted:
            return None
        # normalize to observed outcome
        return (bool(p.accepted), tuple(p.state[:self.n_obs]), p.reward,
                bool(p.terminated), tuple(bool(x) for x in p.invariants))

    def _record_outcome(self, t: Transition, predicted=None):
        actual_obs_outcome = (bool(t.accepted), t.after_obs, t.reward,
                              bool(t.terminated), t.invariants)
        if predicted is not None and predicted != actual_obs_outcome:
            self.counterexamples += 1
            if self.first_contradiction_action is None:
                self.first_contradiction_action = t.step_index
            self.contradiction_trace.append({
                "action_index": t.step_index, "source": t.source,
                "before": list(t.before_obs), "action": t.action,
                "predicted": {"accepted": predicted[0], "state": list(predicted[1]),
                              "reward": predicted[2], "terminated": predicted[3],
                              "invariants": list(predicted[4])},
                "observed": {"accepted": actual_obs_outcome[0],
                             "state": list(actual_obs_outcome[1]),
                             "reward": actual_obs_outcome[2],
                             "terminated": actual_obs_outcome[3],
                             "invariants": list(actual_obs_outcome[4])},
            })
            return True
        return False

    def _update_same_context(self, t: Transition):
        key = (t.before_obs, t.action)
        outcome = (bool(t.accepted), t.after_obs, t.reward,
                   bool(t.terminated), t.invariants)
        if key in self.same_context_outcomes:
            if self.same_context_outcomes[key] != outcome:
                if self.need_state_action is None:
                    self.need_state_action = t.step_index
                return True
        else:
            self.same_context_outcomes[key] = outcome
        return False

    # ---------------- model construction ---------------------------------------
    def _assemble_visible_model(self):
        if not self.action_rules:
            return None
        # only keep labels with rules; assemble with all visible vars
        types = _types_for(self.initial_obs, self.transitions, self.n_obs)
        if types is None:
            return None
        model = _assemble_model(
            self.env_id, self.obs_names, types, self.initial_obs, self.action_rules,
            status="SUPPORTED_WITHIN_SCOPE",
            metadata={"partial": True, "config": self.config},
        )
        return model

    def _refit_dirty_actions(self, dirty: Optional[set] = None):
        """Incremental update: only refit actions whose evidence/rule changed."""
        if dirty is None:
            dirty = set(self.labels)
        types = _types_for(self.initial_obs, self.transitions, self.n_obs)
        if types is None:
            return
        self.obs_types = types
        changed = False
        for label in sorted(dirty):
            recs_label = [t for t in self.transitions if t.action == label]
            if not recs_label:
                continue
            rule, ok, reason = _fit_action_visible(label, self.transitions, self.obs_names,
                                                   types, self.n_obs)
            if rule is not None:
                self.action_rules[label] = rule
                changed = True
                # verify rule against all evidence for this label
                fit_ok = True
                for t in recs_label:
                    try:
                        out = rule.precondition  # placeholder; actual verification below via model
                    except Exception:
                        pass
            # status is evaluated after model assembly against all transitions
            if not ok:
                self.rule_reasons[label] = reason or "fit_failed"
        if changed:
            self.visible_model = self._assemble_visible_model()
            self._refresh_visible_statuses()
            self.model = self.visible_model
            self.gate = GatedModel(self.model, self.config, self.rule_statuses, None) if self.model else None
            self.construction_revisions += 1

    def _refresh_visible_statuses(self):
        if self.visible_model is None:
            return
        for label in self.labels:
            recs = [t for t in self.transitions if t.action == label]
            if label not in self.visible_model.actions:
                self.rule_statuses[label] = "INSUFFICIENT"
                self.rule_reasons.setdefault(label, "no_rule")
                continue
            if not recs:
                self.rule_statuses[label] = "INSUFFICIENT"
                self.rule_reasons[label] = "no_observed_transition"
                continue
            bad = []
            for t in recs:
                try:
                    out = self.visible_model.step(t.before_obs, label)
                except Exception as exc:
                    bad.append(f"exception:{type(exc).__name__}")
                    break
                if not _outcome_same(out, t.accepted, t.after_obs, t.reward, t.terminated, t.invariants):
                    bad.append("model_mismatch_on_evidence")
                    break
            if bad:
                self.rule_statuses[label] = "CONTRADICTED"
                self.rule_reasons[label] = ",".join(bad)
            else:
                self.rule_statuses[label] = "SURVIVED"
                self.rule_reasons[label] = "consistent_with_observed_evidence"

    # ---------------- latent hypothesis evaluation/experiments -----------------
    def _attempt_log(self, hyp: LatentHypothesis, idx: int, outcome: str, detail: str,
                     at_action: int):
        rec = {
            "run_id": f"{self.env_id}:{self.config}:{self.budget}",
            "env_id": self.env_id, "config": self.config, "budget": self.budget,
            "hypothesis_index": idx,
            "family": hyp.family, "params": hyp.params, "initial": list(hyp.initial),
            "name": hyp.name, "complexity": hyp.complexity,
            "generated_at_action": at_action,
            "outcome": outcome, "detail": detail,
        }
        self.hypothesis_attempts.append(rec)
        return len(self.hypothesis_attempts) - 1

    def _fit_pool_batch(self, consistent, max_models: int):
        """Synthesize at most max_models candidate models from consistent hypotheses."""
        added = 0
        at = self.actions_used()
        for hyp, lat, idx in consistent:
            if idx in self.eliminated_hyp_indices:
                continue
            fitted, err = fit_latent_candidate(
                hyp, self.nodes, self.transitions, self.labels, self.initial_obs,
                self.env_id, precomputed_lat=lat)
            if fitted is None:
                self._attempt_log(hyp, idx, "fit_failed", err or "fit_failed", at)
                continue
            model, statuses, reasons, lats = fitted
            self.candidate_model_constructions += 1
            att_idx = self._attempt_log(hyp, idx, "consistent_candidate",
                                        "fits_all_observed_evidence", at)
            self.attempts_by_hyp_index[idx] = att_idx
            cand = Candidate(hyp, model, statuses, reasons, lats, att_idx, at, idx)
            self.candidate_pool.append(cand)
            added += 1
            if self.first_consistent_hypothesis_action is None:
                self.first_consistent_hypothesis_action = at
            if added >= max_models:
                break
        return added

    def _generate_hypotheses(self):
        if not self.latent_enabled:
            return
        if self.all_hypotheses is None:
            self.all_hypotheses = generate_hypotheses(self.labels)
        at = self.actions_used()
        if self.first_hypothesis_action is None:
            self.first_hypothesis_action = at
        self.hypotheses_evaluated = True
        consistent = []
        for idx, hyp in enumerate(self.all_hypotheses):
            if idx in self.eliminated_hyp_indices:
                continue
            lat, reason = _hypothesis_consistent(hyp, self.nodes, self.transitions, self.obs_names)
            if lat is None:
                self._attempt_log(hyp, idx, "inconsistent", reason or "inconsistent", at)
                self.eliminated_hyp_indices.add(idx)
            else:
                consistent.append((hyp, lat, idx))
        # Fit only the simplest K consistent hypotheses; defer the rest.
        k = 4
        self._fit_pool_batch(consistent, k)
        # Keep deferred consistent hypotheses (not logged as attempts until investigated).
        fitted_indices = {c.hyp_index for c in self.candidate_pool}
        self.deferred_consistent = [x for x in consistent
                                    if x[2] not in fitted_indices]
        # Record deferred consistent hypotheses as not yet selected attempts? They were
        # generated and logically checked, so preserve that outcome.
        for hyp, lat, idx in self.deferred_consistent:
            self._attempt_log(hyp, idx, "consistent_deferred",
                              "consistent_with_evidence_not_yet_model_fitted", at)
        if not self.candidate_pool and self.deferred_consistent:
            self._fit_pool_batch(self.deferred_consistent, k)
            self.deferred_consistent = self.deferred_consistent[k:]
        if not self.candidate_pool:
            self.hypothesis_search_exhausted = True

    def _refit_candidates(self):
        """Re-evaluate candidate pool after new real evidence."""
        if not self.candidate_pool:
            return
        kept: List[Candidate] = []
        at = self.actions_used()
        for cand in self.candidate_pool:
            hyp_idx = cand.hyp_index
            lat, reason = _hypothesis_consistent(cand.hyp, self.nodes, self.transitions, self.obs_names)
            if lat is None:
                self._attempt_log(cand.hyp, hyp_idx,
                                  "eliminated_by_evidence", reason or "inconsistent", at)
                self.eliminated_hyp_indices.add(hyp_idx)
                continue
            fitted, err = fit_latent_candidate(
                cand.hyp, self.nodes, self.transitions, self.labels,
                self.initial_obs, self.env_id, precomputed_lat=lat)
            if fitted is None:
                kept.append(cand)
                continue
            model, statuses, reasons, lats = fitted
            self.candidate_model_constructions += 1
            cand.model = model
            cand.statuses = statuses
            cand.reasons = reasons
            cand.node_latents = lats
            kept.append(cand)
        self.candidate_pool = kept

    def _candidate_signature(self, cand: Candidate, seq: Tuple[str, ...]):
        return _model_signature_sequence(cand.model, tuple(cand.model.initial), seq, self.n_obs)

    def _visible_signature(self, seq: Tuple[str, ...]):
        if self.visible_model is None:
            return None
        return _model_signature_sequence(self.visible_model, tuple(self.visible_model.initial), seq, self.n_obs)

    def _choose_sequence(self, candidates: List[Candidate], mode: str, min_len: int = 1):
        """Choose a real action sequence to distinguish candidates/visible model.

        D: first differentiating sequence (shortest, deterministic order).
        E: maximum expected hypothesis-elimination information gain per real action.
        """
        if not self.sequence_cache:
            return None
        # compute signatures once
        seq_list = self.sequence_cache
        cand_sigs = {i: [self._candidate_signature(c, s) for s in seq_list]
                     for i, c in enumerate(candidates)}
        vis_sigs = [self._visible_signature(s) for s in seq_list] if candidates else []
        best = None
        best_score = None
        n = len(candidates)
        for si, seq in enumerate(seq_list):
            if len(seq) < min_len:
                continue
            if tuple(seq) in self.executed_sequences or tuple(seq) in self.observed_histories:
                continue
            if len(seq) > self.remaining():
                continue
            sigs = [cand_sigs[i][si] for i in range(n)]
            groups: Dict[Any, int] = {}
            for sg in sigs:
                groups[sg] = groups.get(sg, 0) + 1
            if n > 1:
                gain = _entropy(list(groups.values()), n)  # prior full entropy log2(n) - conditional
                # actual info gain = H(uniform prior) - sum_g (|g|/n)*H(group)
                h0 = _entropy([1] * n, n)
                hcond = sum((cnt / n) * _entropy([1] * cnt, cnt) for cnt in groups.values())
                gain = h0 - hcond
                differentiates = len(groups) > 1
            else:
                # One candidate: prefer evidence differing from current visible-only model.
                vs = vis_sigs[si] if vis_sigs else None
                differentiates = bool(vs is not None and vs != sigs[0])
                gain = 1.0 if differentiates else 0.0
            if not differentiates:
                continue
            score = gain / len(seq) if mode == "E" else 1.0
            if best is None or (score > best_score + 1e-12) or (
                    abs(score - (best_score or 0.0)) <= 1e-12 and (len(seq), si) < (len(best), best_idx)):
                best = seq
                best_score = score
                best_idx = si
        return best

    def _execute_sequence(self, seq: Sequence[str], source: str) -> List[Transition]:
        if not seq or len(seq) > self.remaining():
            return []
        self.adapter.restore(self.nodes[self.root_id].snapshot)
        node_id = self.root_id
        rows: List[Transition] = []
        for label in seq:
            t = self._execute_action_from_node(node_id, label, source)
            self._update_same_context(t)
            rows.append(t)
            node_id = t.child_id
        self.executed_sequences.add(tuple(seq))
        self.total_sequence_runs += 1
        if source.startswith("targeted") or source.startswith("validation") or source.startswith("hypothesis"):
            self.targeted_experiments += 1
        self.transitions.extend([])  # executed already appended in _execute_action
        return rows

    def _validate_candidate(self, cand: Candidate, seq: Tuple[str, ...]):
        """Execute up to two fresh sequences; candidate model is frozen during validation."""
        seqs = [tuple(seq)]
        # Choose a second fresh sequence distinguishing candidate from visible model.
        for s2 in self.sequence_cache:
            if len(seqs) >= 3:
                break
            if len(s2) < 2:
                continue
            if tuple(s2) in self.executed_sequences or tuple(s2) in self.observed_histories:
                continue
            if tuple(s2) == tuple(seq) or len(s2) > self.remaining():
                continue
            vs = self._visible_signature(s2)
            cs = self._candidate_signature(cand, s2)
            if vs is not None and vs != cs:
                seqs.append(tuple(s2))
        actual_sigs = []
        pred_sigs = []
        for sq in seqs:
            if len(sq) > self.remaining():
                break
            rows = self._execute_sequence(sq, "validation_candidate")
            if not rows:
                break
            actual_sig = tuple((bool(t.accepted), t.after_obs, t.reward,
                                bool(t.terminated), t.invariants) for t in rows)
            pred_sig = _model_signature_sequence(cand.model, tuple(cand.model.initial), sq, self.n_obs)
            actual_sigs.append(actual_sig)
            pred_sigs.append(pred_sig)
        if not actual_sigs:
            return False, "no_budget"
        if len(actual_sigs) < len(seqs):
            # Truncated suite: require at least one full sequence and treat as failed if mismatch.
            pass
        if all(a == p for a, p in zip(actual_sigs, pred_sigs)):
            return True, f"candidate_predicted_{len(actual_sigs)}_fresh_sequences_exactly"
        return False, "candidate_mismatch_on_fresh_sequence"

    def _adopt_candidate(self, cand: Candidate):
        # Refit with all evidence including validation rows, preserve hypothesis.
        lat, reason = _hypothesis_consistent(cand.hyp, self.nodes, self.transitions, self.obs_names)
        if lat is None:
            return False
        fitted, err = fit_latent_candidate(
            cand.hyp, self.nodes, self.transitions, self.labels, self.initial_obs,
            self.env_id, precomputed_lat=lat)
        if fitted is None:
            return False
        model, statuses, reasons, lats = fitted
        self.candidate_model_constructions += 1
        self.model = model
        self.visible_model = None
        self.node_latents = lats
        self.adopted_hyp = cand.hyp
        self.latent_adopted = True
        self.adopted_attempt = cand
        self.rule_statuses = dict(statuses)
        self.rule_reasons = dict(reasons)
        self.gate = GatedModel(model, self.config, self.rule_statuses, None)
        self.construction_revisions += 1
        self.first_validated_action = self.actions_used()
        self.validated_final = True
        self.failure_stage = None
        self._update_attempt(cand, "validated", "independent fresh sequence prediction exact")
        return True

    def _update_attempt(self, cand: Candidate, outcome: str, detail: str):
        if 0 <= cand.attempt_index < len(self.hypothesis_attempts):
            self.hypothesis_attempts[cand.attempt_index]["outcome"] = outcome
            self.hypothesis_attempts[cand.attempt_index]["detail"] = detail

    def _run_latent_episode(self) -> bool:
        """Advance hypothesis evaluation/experiments. Returns True if work done."""
        if not self.latent_enabled:
            return False
        if self.hypothesis_search_exhausted and not self.candidate_pool:
            return False
        if not self.hypotheses_evaluated:
            self._generate_hypotheses()
            if not self.candidate_pool:
                return True
        if not self.candidate_pool and self.deferred_consistent:
            k = 4
            self._fit_pool_batch(self.deferred_consistent, k)
            self.deferred_consistent = self.deferred_consistent[k:]
        if not self.candidate_pool:
            return False
        self._refit_candidates()
        if not self.candidate_pool:
            self.failure_stage = self.failure_stage or "candidate_pool_empty_after_refit"
            return True
        pool_sorted = sorted(self.candidate_pool, key=lambda c: (c.hyp.complexity, c.hyp_index))
        if len(pool_sorted) > 1:
            seq = self._choose_sequence(pool_sorted, "E" if self.info_guided else "D")
            if seq is not None:
                rows = self._execute_sequence(seq, "targeted_hypothesis_experiment")
                if not rows:
                    return False
                self._refit_candidates()
                if not self.candidate_pool and self.deferred_consistent:
                    k = 4
                    self._fit_pool_batch(self.deferred_consistent, k)
                    self.deferred_consistent = self.deferred_consistent[k:]
                if not self.candidate_pool:
                    self.failure_stage = "all_candidates_eliminated_by_evidence"
                return True
            self.failure_stage = "competing_hypotheses_behaviorally_equivalent_on_probes"
            # Only validate a representative if it differs from the visible-only model
            # on a fresh sequence; otherwise collect more evidence through exploration.
            cand = pool_sorted[0]
            seq = self._choose_sequence([cand], "E" if self.info_guided else "D", min_len=2)
            if seq is None:
                return False
        else:
            cand = pool_sorted[0]
            seq = self._choose_sequence([cand], "E" if self.info_guided else "D", min_len=2)
            if seq is None:
                self.failure_stage = "no_fresh_sequence_distinguishes_candidate_from_visible"
                return False
        if seq is None or len(seq) > self.remaining():
            self.failure_stage = "no_sequence_or_budget_for_validation"
            return False
        ok, detail = self._validate_candidate(cand, seq)
        if ok:
            self._refit_candidates()
            if any(c.hyp_index == cand.hyp_index for c in self.candidate_pool):
                self._adopt_candidate(cand)
                return True
            self.failure_stage = "validated_candidate_failed_refit"
            return True
        self.validation_failures += 1
        self._update_attempt(cand, "eliminated_by_validation", detail)
        self._refit_candidates()
        if not self.candidate_pool and self.deferred_consistent:
            k = 4
            self._fit_pool_batch(self.deferred_consistent, k)
            self.deferred_consistent = self.deferred_consistent[k:]
        self.failure_stage = "validation_failed"
        return True

    # ---------------- exploration / main loop ----------------------------------
    def _next_exploration_action(self) -> str:
        """Continuous De Bruijn exploration plus varied blocks after its cycle.

        De Bruijn order 4 covers every 4-action word for <=3 actions, so hidden
        mechanisms needing multi-step histories are exercised without restarting.
        """
        # Initial segment: De Bruijn walk from root (continuous path).
        if self._walk_pos < len(self._walk_actions):
            label = self._walk_actions[self._walk_pos]
            self._walk_pos += 1
            self._last_explore_action = label
            return label
        # After De Bruijn cycle: varied block/random schedule, still following one path.
        if self._schedule_pos >= len(self._schedule):
            self._schedule = _exploration_schedule(self.labels, self.budget * 2 + 32,
                                                   self.seed + self.actions_used())
            self._schedule_pos = 0
        label = self._schedule[self._schedule_pos]
        self._schedule_pos += 1
        self._last_explore_action = label
        return label

    def _explore_one(self):
        label = self._next_exploration_action()
        node_id = self.current_node_id
        pred = self._predict_node(node_id, label)
        t = self._execute_action_from_node(node_id, label, "incremental_exploration")
        conflict = self._update_same_context(t)
        self._record_outcome(t, pred)
        self.current_node_id = t.child_id
        return t, pred, conflict

    def run(self) -> Phase21Result:
        t0 = time.perf_counter()
        c0 = time.process_time()
        error = None
        try:
            self._init()
            # Small initial partial construction: observe a handful of actions, then fit.
            initial_probe = min(self.budget, max(1, min(4, len(self.labels))))
            for _ in range(initial_probe):
                if self.remaining() <= 0:
                    break
                t, _, _ = self._explore_one()
                self._refit_dirty_actions({t.action})
            # Main incremental loop
            while self.remaining() > 0:
                # Detect/act on hidden-state need before further exploration.
                if self.latent_enabled:
                    # If a latent model was adopted but the latest transition contradicted it,
                    # roll back and retry hypothesis search on all evidence.
                    if self.latent_adopted and self.contradiction_trace:
                        last = self.contradiction_trace[-1]
                        if last["action_index"] > (self.first_validated_action or -1) and \
                                last["action_index"] == self.actions_used():
                            self.rollbacks += 1
                            self.latent_adopted = False
                            self.validated_final = False
                            self.adopted_hyp = None
                            self.model = None
                            self.gate = None
                            self.node_latents = {}
                            self.candidate_pool = []
                            self.hypotheses_evaluated = False
                            self.hypothesis_search_exhausted = False
                            self.eliminated_hyp_indices = set()
                            self.failure_stage = "adopted_latent_contradicted_rollback"
                            self._refit_dirty_actions(set(self.labels))
                    warmup = min(45, max(8, self.budget // 2))
                    need_latent = (
                        self.need_state_action is not None
                        and self.actions_used() >= warmup
                        and self.need_state_action <= self.actions_used()
                    )
                    if need_latent and not self.latent_adopted and self.remaining() > 0:
                        did = self._run_latent_episode()
                        if did:
                            continue
                # If no latent work, do next incremental exploration action.
                t, pred, conflict = self._explore_one()
                # Incremental partial model update: refit only affected action when the
                # model had no prediction or was contradicted/conflicted. Unaffected
                # validated action rules are preserved.
                if not self.latent_adopted:
                    dirty = set()
                    actual_outcome = (bool(t.accepted), t.after_obs, t.reward,
                                      bool(t.terminated), t.invariants)
                    if pred is None:
                        if t.action not in self.action_rules and \
                                self.rule_statuses.get(t.action) != "CONTRADICTED":
                            dirty.add(t.action)
                    elif pred != actual_outcome:
                        if self.rule_statuses.get(t.action) != "CONTRADICTED" or conflict:
                            dirty.add(t.action)
                    if conflict:
                        dirty.add(t.action)
                    if dirty:
                        self._refit_dirty_actions(dirty)
                    elif self.visible_model is not None:
                        # no new rule fit needed; retain unaffected rules
                        pass
            # End of discovery: ensure final incremental visible model is fit to all evidence.
            if not self.latent_adopted:
                self._refit_dirty_actions(set(self.labels))
                if self.visible_model is not None:
                    self._refresh_visible_statuses()
                    self.model = self.visible_model
                    self.gate = GatedModel(self.model, self.config,
                                           self.rule_statuses, None)
            else:
                # final refit of adopted latent model on all evidence, if possible
                lat, reason = _hypothesis_consistent(self.adopted_hyp, self.nodes,
                                                      self.transitions, self.obs_names)
                if lat is not None:
                    fitted, err = fit_latent_candidate(
                        self.adopted_hyp, self.nodes, self.transitions, self.labels,
                        self.initial_obs, self.env_id, precomputed_lat=lat)
                    if fitted is not None:
                        model, statuses, reasons, lats = fitted
                        self.model = model
                        self.node_latents = lats
                        self.rule_statuses = dict(statuses)
                        self.rule_reasons = dict(reasons)
                        self.gate = GatedModel(model, self.config, self.rule_statuses, None)
                else:
                    self.validated_final = False
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        if self.model is None:
            self.model = UnknownModel(self.env_id, error or "no_partial_model",
                                      metadata={"labels": self.labels})
            self.gate = GatedModel(self.model, self.config,
                                   {l: "INSUFFICIENT" for l in self.labels}, "no_model")
            self.rule_statuses = {l: "INSUFFICIENT" for l in self.labels}
            self.rule_reasons = {l: "no_model" for l in self.labels}
        wall = time.perf_counter() - t0
        cpu = time.process_time() - c0
        counters = self.adapter.counters.as_dict()
        metrics = {
            "hypothesis_attempts": len(self.hypothesis_attempts),
            "incorrect_hypotheses_eliminated": sum(
                1 for a in self.hypothesis_attempts
                if a["outcome"] in ("inconsistent", "fit_failed", "eliminated_by_evidence",
                                    "eliminated_by_experiment", "eliminated_by_validation")),
            "environmental_attempts": self.total_sequence_runs + len(self.transitions),
            "targeted_experiments": self.targeted_experiments,
            "sequence_runs": self.total_sequence_runs,
            "construction_attempts": self.construction_revisions,
            "candidate_model_constructions": self.candidate_model_constructions,
            "real_action_executions": self.actions_used(),
            "observations": int(counters.get("observations", 0)),
            "resets": int(counters.get("resets", 0)),
            "snapshots": int(counters.get("snapshots", 0)),
            "restores": int(counters.get("restores", 0)),
            "counterexamples": self.counterexamples,
            "first_contradiction_action": self.first_contradiction_action,
            "need_state_recognized_action": self.need_state_action,
            "first_hypothesis_action": self.first_hypothesis_action,
            "first_consistent_hypothesis_action": self.first_consistent_hypothesis_action,
            "first_validated_action": self.first_validated_action,
            "validated_latent_discovery": bool(self.validated_final and self.latent_adopted),
            "latent_state_discovered": bool(self.validated_final and self.latent_adopted),
            "discovered_latent_vars": list(self.adopted_hyp.var_names) if self.adopted_hyp else [],
            "discovered_hypothesis": self.adopted_hyp.name if self.adopted_hyp else None,
            "discovered_hypothesis_params": self.adopted_hyp.params if self.adopted_hyp else None,
            "latent_complexity": self.adopted_hyp.complexity if self.adopted_hyp else 0,
            "rollbacks": self.rollbacks,
            "validation_failures": self.validation_failures,
            "failure_stage": self.failure_stage,
            "model_revisions": self.construction_revisions,
            "hypothesis_search_exhausted": self.hypothesis_search_exhausted,
            "graph_ir_compilable": False,
        }
        # Graph IR serialization check for non-unknown model.
        if not isinstance(self.model, UnknownModel):
            try:
                spec = self.model.compile_graph_ir()
                metrics["graph_ir_compilable"] = bool(isinstance(spec, dict) and spec.get("variables"))
            except Exception:
                metrics["graph_ir_compilable"] = False
        return Phase21Result(
            config=self.config, env_id=self.env_id, budget=self.budget,
            model=self.model, gate=self.gate,
            rule_status=dict(self.rule_statuses), rule_reasons=dict(self.rule_reasons),
            model_status=getattr(self.model, "status", "UNKNOWN"),
            unresolved=list(getattr(self.model, "unresolved", [])),
            discovery_wall_seconds=wall, discovery_cpu_seconds=cpu,
            counters=counters, metrics=metrics,
            hypotheses=self.hypothesis_attempts,
            contradiction_trace=self.contradiction_trace,
            error=error,
        )


def construct_phase21(config: str, env_id: str, world: BenchmarkWorld, budget: int,
                      seed: int = 2026) -> Phase21Result:
    if config in ("A", "B"):
        budget_adjusted_to = budget
        res = None
        last_exc = None
        # Phase17/Phase20 baseline can exceed a tiny action budget by one in its
        # own validation loop. Retry with the largest allowed budget that respects
        # the experiment's action cap; never exceed the cap.
        for try_budget in range(budget, -1, -1):
            try:
                res = _artifact_world(config, world, env_id, try_budget, seed)
                budget_adjusted_to = try_budget
                last_exc = None
                break
            except RuntimeError as exc:
                last_exc = exc
                if "action budget exceeded" not in str(exc):
                    raise
                continue
        if res is None:
            from phase17.model import UnknownModel as _UM
            class _Fallback:
                pass
            res = _Fallback()
            res.model = _UM(env_id, f"baseline_budget_error:{last_exc}")
            res.gate = GatedModel(res.model, config, {}, "baseline_budget_error")
            res.rule_status = {}
            res.rule_reasons = {}
            res.model_status = "UNKNOWN"
            res.unresolved = [str(last_exc)]
            res.counters = {"actions": 0, "observations": 0, "resets": 0}
            res.stage_actions = {}
            res.contradictions = []
            res.discovery_seconds = 0.0
            res.cpu_seconds = 0.0
            res.error = str(last_exc)
        # Normalize Phase20 ConstructionResult to Phase21Result.
        metrics = {
            "hypothesis_attempts": 0,
            "incorrect_hypotheses_eliminated": 0,
            "environmental_attempts": int(res.counters.get("actions", 0)),
            "targeted_experiments": 0,
            "sequence_runs": 0,
            "construction_attempts": 0,
            "candidate_model_constructions": 0,
            "real_action_executions": int(res.counters.get("actions", 0)),
            "observations": int(res.counters.get("observations", 0)),
            "resets": int(res.counters.get("resets", 0)),
            "snapshots": int(res.counters.get("snapshots", 0)),
            "restores": int(res.counters.get("restores", 0)),
            "counterexamples": len(res.contradictions),
            "first_contradiction_action": None,
            "need_state_recognized_action": None,
            "first_hypothesis_action": None,
            "first_consistent_hypothesis_action": None,
            "first_validated_action": None,
            "validated_latent_discovery": False,
            "latent_state_discovered": False,
            "discovered_latent_vars": [],
            "discovered_hypothesis": None,
            "discovered_hypothesis_params": None,
            "latent_complexity": 0,
            "rollbacks": 0,
            "validation_failures": 0,
            "failure_stage": "baseline_no_latent_generation",
            "model_revisions": 0,
            "hypothesis_search_exhausted": False,
            "graph_ir_compilable": False,
            "phase20_stage_actions": res.stage_actions,
            "phase20_budget_adjusted_to": budget_adjusted_to,
        }
        if not isinstance(res.model, UnknownModel):
            try:
                spec = res.model.compile_graph_ir()
                metrics["graph_ir_compilable"] = bool(isinstance(spec, dict) and spec.get("variables"))
            except Exception:
                metrics["graph_ir_compilable"] = False
        return Phase21Result(
            config=config, env_id=env_id, budget=budget,
            model=res.model, gate=res.gate,
            rule_status=dict(res.rule_status), rule_reasons=dict(res.rule_reasons),
            model_status=res.model_status, unresolved=list(res.unresolved),
            discovery_wall_seconds=res.discovery_seconds,
            discovery_cpu_seconds=res.cpu_seconds,
            counters=dict(res.counters), metrics=metrics,
            hypotheses=[], contradiction_trace=list(res.contradictions),
            error=res.error, frozen_phase20=True,
        )
    return IncrementalConstructor(world, config, env_id, budget, seed=seed).run()
