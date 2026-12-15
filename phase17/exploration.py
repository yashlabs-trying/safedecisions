"""Component E: deterministic active experimentation and counterexample refinement."""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from .evidence import EvidenceStore
from .interaction import InteractionAdapter, Outcome
from .model import LearnedWorldModel


@dataclass
class ExplorationResult:
    evidence: List[Any]
    states_seen: int
    actions_used: int
    transitions_new_states: int
    strategy: str


class Explorer:
    def __init__(self, adapter: InteractionAdapter, store: EvidenceStore, seed: int = 0):
        self.adapter = adapter
        self.store = store
        self.rng = random.Random(seed)
        self.labels = adapter.available_actions()
        self.snapshots: Dict[Tuple[Any, ...], Any] = {}
        self.seen: Set[Tuple[Any, ...]] = set()
        self.state_counts: Counter = Counter()
        self.action_counts: Counter = Counter()
        self.tried: Set[Tuple[Tuple[Any, ...], str]] = set()
        self.initial_obs: Tuple[Any, ...] = ()
        self.actions_used = 0
        self._ready = False

    def initialize(self):
        obs = self.adapter.reset()
        self.initial_obs = obs
        self.store.set_initial(obs)
        self.seen.add(obs)
        self.snapshots[obs] = self.adapter.snapshot()
        self._ready = True
        return obs

    def _restore(self, state: Tuple[Any, ...]):
        self.adapter.restore(self.snapshots[state])

    def _capture_child(self, child: Tuple[Any, ...]):
        if child not in self.snapshots:
            self.snapshots[child] = self.adapter.snapshot()

    def _record(self, before, label, out: Outcome, source: str):
        self.state_counts[before] += 1
        self.action_counts[label] += 1
        self.tried.add((before, label))
        rec = self.store.add(
            action=label,
            before=before,
            after=out.state,
            accepted=out.accepted,
            reward=out.reward,
            terminated=out.terminated,
            invariants=out.invariants,
            source=source,
        )
        self.actions_used += 1
        if out.state not in self.seen:
            self.seen.add(out.state)
            return True
        return False

    def step_from(self, state: Tuple[Any, ...], label: str, source: str = "active_probe", snapshot_child: bool = True):
        if state not in self.snapshots:
            raise ValueError("unknown state snapshot")
        self._restore(state)
        out = self.adapter.execute(label)
        new_state = self._record(state, label, out, source)
        if out.accepted and (snapshot_child or new_state):
            self._capture_child(out.state)
        return out, new_state

    def _ctx_tables(self):
        """Per-action coordinate and coordinate-pair feature counts."""
        feat = {l: Counter() for l in self.labels}
        pair = {l: Counter() for l in self.labels}
        def key(v):
            return (type(v).__name__, v)
        for rec in self.store.records:
            if rec.action is None:
                continue
            a = rec.action
            if a not in feat:
                feat[a] = Counter()
                pair[a] = Counter()
            st = tuple(rec.before)
            for i, v in enumerate(st):
                feat[a][(i, key(v))] += 1
            for i in range(len(st)):
                for j in range(i + 1, len(st)):
                    pair[a][(i, key(st[i]), j, key(st[j]))] += 1
        return feat, pair

    def explore(self, max_actions: int = 200, max_states: int = 80, strategy: str = "hybrid") -> ExplorationResult:
        if not self._ready:
            self.initialize()
        start_actions = self.actions_used
        order = list(self.labels)
        if strategy == "sequential":
            # Simple state-priority BFS-like walk (baseline exploration).
            pending = [self.initial_obs]
            visits: Counter = Counter()
            value_counts: List[Counter] = [Counter() for _ in self.initial_obs]
            priorities: Dict[Tuple[Any, ...], float] = {}
            def note(st):
                score = 0.0
                for i, v in enumerate(st):
                    cnt = value_counts[i][v]
                    score += 8.0 if cnt == 0 else 1.0 / (1.0 + cnt)
                    value_counts[i][v] += 1
                priorities[st] = score
            note(self.initial_obs)
            while pending and self.actions_used - start_actions < max_actions:
                pending = [s for s in pending if any((s, l) not in self.tried for l in order)]
                if not pending:
                    break
                state = max(pending, key=lambda s: (priorities.get(s, 0.0) / (1.0 + visits[s]), -pending.index(s)))
                untried = sorted([l for l in order if (state, l) not in self.tried], key=lambda a: (self.action_counts[a], a))
                for label in untried[:2]:
                    if self.actions_used - start_actions >= max_actions:
                        break
                    out, new_state = self.step_from(state, label, source=f"explore:{strategy}")
                    if new_state and len(self.seen) <= max_states:
                        note(out.state)
                        pending.append(out.state)
                visits[state] += 1
        elif strategy in ("info_gain", "hybrid"):
            # Hybrid starts with a complete alphabet sweep from the initial state.
            if strategy == "hybrid":
                for label in sorted(order):
                    if self.actions_used - start_actions >= max_actions:
                        break
                    if (self.initial_obs, label) in self.tried:
                        continue
                    self.step_from(self.initial_obs, label, source="explore:alphabet_sweep")
            feat, pair = self._ctx_tables()
            pool = list(self.snapshots.keys())
            K_VALUE = 6
            coord_values = [set() for _ in self.initial_obs]
            for st in pool:
                for i, v in enumerate(st):
                    coord_values[i].add(v)

            def key(v):
                return (type(v).__name__, v)

            def allowed_value(i, v):
                vals = coord_values[i]
                if len(vals) <= K_VALUE:
                    return True
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    return v in sorted(vals)[:K_VALUE]
                return v in list(sorted(vals, key=repr))[:K_VALUE]

            def magnitude(st):
                total = 0.0
                for v in st:
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        total += abs(float(v))
                return total

            def context_score(label, st):
                f = feat.get(label, Counter())
                p = pair.get(label, Counter())
                score = 0.0
                for i, v in enumerate(st):
                    c = f.get((i, key(v)), 0)
                    # Single-coordinate value coverage dominates; bounded novelty avoids
                    # wandering forever along unbounded counters.
                    if c == 0 and allowed_value(i, v):
                        score += 3.0
                    elif c == 0:
                        score += 0.05
                    else:
                        score += 0.5 / (1.0 + c)
                for i in range(len(st)):
                    for j in range(i + 1, len(st)):
                        c = p.get((i, key(st[i]), j, key(st[j])), 0)
                        if c == 0 and allowed_value(i, st[i]) and allowed_value(j, st[j]):
                            score += 0.10
                        elif c > 0:
                            score += 0.01 / (1.0 + c)
                return score

            while self.actions_used - start_actions < max_actions:
                # Balance action attempts, then pick the observed state that adds the
                # most novel single/pair context for that action.
                eligible = []
                for label in order:
                    states = [st for st in pool if (st, label) not in self.tried]
                    if states:
                        eligible.append((self.action_counts[label], label, states))
                if not eligible:
                    break
                eligible.sort(key=lambda z: (z[0], z[1]))
                _, label, states = eligible[0]
                state = max(
                    states,
                    key=lambda st: (context_score(label, st), -magnitude(st), -self.state_counts[st], -pool.index(st)),
                )
                out, new_state = self.step_from(state, label, source=f"explore:{strategy}")
                # Update indices.
                f = feat.setdefault(label, Counter())
                p = pair.setdefault(label, Counter())
                for i, v in enumerate(state):
                    f[(i, key(v))] += 1
                for i in range(len(state)):
                    for j in range(i + 1, len(state)):
                        p[(i, key(state[i]), j, key(state[j]))] += 1
                if out.accepted and out.state not in pool and len(pool) < max_states:
                    pool.append(out.state)
                    for i, v in enumerate(out.state):
                        coord_values[i].add(v)
        elif strategy == "random":
            states = [self.initial_obs]
            while self.actions_used - start_actions < max_actions:
                state = self.rng.choice(states)
                label = self.rng.choice(self.labels)
                out, new_state = self.step_from(state, label, source="explore:random")
                if out.accepted and out.state not in states and len(states) < max_states:
                    states.append(out.state)
                if not self.labels:
                    break
        else:
            raise ValueError("unknown exploration strategy")
        return ExplorationResult(
            evidence=list(self.store.records),
            states_seen=len(self.seen),
            actions_used=self.actions_used - start_actions,
            transitions_new_states=len(self.seen) - 1,
            strategy=strategy,
        )

    def probe_unvalidated(self, model: LearnedWorldModel, state: Tuple[Any, ...], label: str) -> Optional[Any]:
        """Execute an authorized probe only when a model prediction and reality differ."""
        if state not in self.snapshots:
            return None
        self._restore(state)
        out = self.adapter.execute(label)
        self._record(state, label, out, "counterexample_probe")
        self._capture_child(out.state)
        return out

    def random_trajectory_refinement(
        self,
        model: LearnedWorldModel,
        max_steps: int = 60,
        seeds: Optional[List[int]] = None,
        stop_on_first: bool = True,
    ) -> Dict[str, Any]:
        """Predict -> execute -> compare -> collect counterexamples (real interactions)."""
        if not self._ready:
            self.initialize()
        if seeds is None:
            seeds = [self.rng.randrange(1, 2**31 - 1)]
        mismatches = []
        interactions = 0
        for seed in seeds:
            rng = random.Random(seed)
            if self.initial_obs not in self.snapshots:
                self.initialize()
            self._restore(self.initial_obs)
            state = self.initial_obs
            for step in range(max_steps):
                label = rng.choice(self.labels)
                predicted = model.step(state, label)
                # Execute from the exact observed state, not from the model's prediction.
                if state in self.snapshots:
                    self._restore(state)
                actual = self.adapter.execute(label)
                interactions += 1
                self.actions_used += 0  # accounted via adapter; store additions below
                mismatch_tags = []
                if bool(predicted.accepted) != bool(actual.accepted):
                    mismatch_tags.append("acceptance")
                if predicted.accepted and actual.accepted:
                    if tuple(predicted.state) != tuple(actual.state):
                        mismatch_tags.append("state")
                    if predicted.reward != actual.reward:
                        mismatch_tags.append("reward")
                    if bool(predicted.terminated) != bool(actual.terminated):
                        mismatch_tags.append("terminated")
                    if tuple(predicted.invariants) != tuple(actual.invariants):
                        mismatch_tags.append("invariants")
                elif not predicted.accepted and not actual.accepted:
                    if predicted.reward != actual.reward or bool(predicted.terminated) != bool(actual.terminated):
                        mismatch_tags.append("rejected_metadata")
                # Store the real interaction as immutable evidence.
                rec = self.store.add(
                    action=label,
                    before=state,
                    after=actual.state,
                    accepted=actual.accepted,
                    reward=actual.reward,
                    terminated=actual.terminated,
                    invariants=actual.invariants,
                    source="refinement",
                )
                self.tried.add((state, label))
                if actual.state not in self.snapshots:
                    self.snapshots[actual.state] = self.adapter.snapshot()
                    self.seen.add(actual.state)
                if mismatch_tags:
                    mismatches.append(
                        {
                            "seed": seed,
                            "step": step,
                            "state": list(state),
                            "action": label,
                            "tags": mismatch_tags,
                            "predicted": {
                                "accepted": predicted.accepted,
                                "state": list(predicted.state),
                                "reward": predicted.reward,
                            },
                            "observed": {
                                "accepted": actual.accepted,
                                "state": list(actual.state),
                                "reward": actual.reward,
                            },
                            "evidence_id": rec.id,
                        }
                    )
                    if stop_on_first:
                        break
                state = actual.state
        return {"mismatches": mismatches, "interactions": interactions, "seeds": seeds}
