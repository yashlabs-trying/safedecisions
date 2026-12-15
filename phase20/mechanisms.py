"""Phase 20 experimental construction mechanisms.

A: existing Phase17 discovery.
B: A + aggressive rule falsification (boundary/exception/alternative counterexample search).
C: B + cross-rule interrogation (dependency/action-ordering/context/hidden-state probes).
D: C + whole-environment adversarial testing (stress trajectories + independent long rollout).

All configurations are capped by the same real-action budget. Mechanisms never inspect
benchmark ids, categories, splits or world internals; they use only observations, actions,
snapshots/restore and Phase17 evidence/model artifacts.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from phase17 import expr as E
from phase17.discovery import DiscoveryResult, discover_environment
from phase17.evidence import EvidenceStore
from phase17.exploration import Explorer
from phase17.interaction import Outcome
from phase17.model import ActionRule, LearnedWorldModel, UnknownModel, synthesize_world_model

from .worlds import BenchmarkWorld, ObservedAdapter


# ---------------------------------------------------------------------------
# Gate / prediction interface
# ---------------------------------------------------------------------------

@dataclass
class GatePrediction:
    emitted: bool
    state: Tuple[Any, ...] = ()
    accepted: bool = False
    reward: Any = 0
    terminated: bool = False
    invariants: Tuple[bool, ...] = ()
    reason: str = ""


class GatedModel:
    """Prediction wrapper that can abstain when rules are unverified/refuted."""

    def __init__(
        self,
        base: Any,
        config: str,
        action_status: Optional[Dict[str, str]] = None,
        fatal_reason: Optional[str] = None,
    ):
        self.base = base
        self.config = config
        self.action_status = dict(action_status or {})
        self.fatal_reason = fatal_reason
        self.is_learned = isinstance(base, LearnedWorldModel)

    def available(self, label: str) -> Tuple[bool, str]:
        if self.fatal_reason:
            return False, self.fatal_reason
        if not self.is_learned:
            return False, "UNKNOWN_MODEL"
        if getattr(self.base, "status", "UNKNOWN") == "UNKNOWN" and self.config == "A":
            return False, "MODEL_STATUS_UNKNOWN"
        if label not in self.base.actions:
            return False, "unknown_action"
        if self.config == "A":
            return True, "baseline"
        status = self.action_status.get(label, "INSUFFICIENT")
        if status == "SURVIVED":
            return True, status
        return False, status

    def predict(self, state: Sequence[Any], label: str) -> GatePrediction:
        ok, reason = self.available(label)
        if not ok:
            return GatePrediction(emitted=False, reason=reason)
        try:
            out = self.base.step(tuple(state), label)
            err = getattr(out, "error", None)
            if err and err != "precondition false":
                return GatePrediction(emitted=False, reason=f"step_error:{err}")
            return GatePrediction(
                emitted=True,
                state=tuple(out.state),
                accepted=bool(out.accepted),
                reward=out.reward,
                terminated=bool(out.terminated),
                invariants=tuple(out.invariants),
                reason=reason,
            )
        except Exception as exc:
            return GatePrediction(emitted=False, reason=f"exception:{type(exc).__name__}:{exc}")


# ---------------------------------------------------------------------------
# Probe engine
# ---------------------------------------------------------------------------

class ProbeEngine:
    def __init__(self, adapter: ObservedAdapter, store: EvidenceStore, explorer: Explorer,
                 model: Any, total_budget: int, seed: int):
        self.adapter = adapter
        self.store = store
        self.explorer = explorer
        self.model = model
        self.total_budget = int(total_budget)
        self.rng = random.Random(seed)
        self.contradictions: List[Dict[str, Any]] = []
        self.probe_log: List[Dict[str, Any]] = []
        self.stage_actions: Dict[str, int] = {
            "exploration": int(adapter.counters.actions),
            "falsification": 0,
            "cross_rule": 0,
            "whole_environment": 0,
        }
        self.contradicted_actions: Set[str] = set()
        self.observation_bank: Dict[Tuple[Any, ...], List[Any]] = {}
        for obs, snap in explorer.snapshots.items():
            self._remember(obs, snap)

    def _remember(self, obs: Tuple[Any, ...], snap: Any):
        bank = self.observation_bank.setdefault(tuple(obs), [])
        # Full snapshots can differ even when visible observation is identical.
        if len(bank) < 80:
            bank.append(snap)

    def refresh_model(self) -> Any:
        try:
            model = synthesize_world_model(
                self.store.environment,
                self.explorer.initial_obs,
                list(self.explorer.labels),
                self.store.records,
                max_depth=4,
            )
        except Exception as exc:
            model = UnknownModel(
                self.store.environment,
                f"unsupported_or_inconsistent: {type(exc).__name__}: {exc}",
                metadata={"labels": list(self.explorer.labels),
                          "initial_state": list(self.explorer.initial_obs)},
            )
        self.model = model
        return model

    def actions_used(self) -> int:
        return int(self.adapter.counters.actions)

    def remaining(self) -> int:
        return max(0, self.total_budget - self.actions_used())

    def _record_actual(self, before_obs: Tuple[Any, ...], label: str,
                       out: Outcome, source: str) -> Any:
        rec = self.store.add(
            action=label,
            before=before_obs,
            after=out.state,
            accepted=out.accepted,
            reward=out.reward,
            terminated=out.terminated,
            invariants=out.invariants,
            source=source,
        )
        self.explorer.seen.add(tuple(before_obs))
        self.explorer.seen.add(tuple(out.state))
        self.explorer.tried.add((tuple(before_obs), label))
        if tuple(out.state) not in self.explorer.snapshots:
            # Caller captures via snapshot after execute; this path is only metadata.
            pass
        return rec

    def _capture(self, out: Outcome):
        snap = self.adapter.snapshot()
        self._remember(tuple(out.state), snap)
        if tuple(out.state) not in self.explorer.snapshots:
            self.explorer.snapshots[tuple(out.state)] = snap
        return snap

    @staticmethod
    def compare(pred: Any, out: Outcome) -> List[str]:
        tags: List[str] = []
        if bool(pred.accepted) != bool(out.accepted):
            tags.append("acceptance")
        if tuple(pred.state) != tuple(out.state):
            tags.append("state")
        if pred.accepted and out.accepted:
            pass
        if pred.reward != out.reward:
            tags.append("reward")
        if bool(pred.terminated) != bool(out.terminated):
            tags.append("terminated")
        if tuple(pred.invariants) != tuple(out.invariants):
            tags.append("invariants")
        return tags

    def _mismatch_record(self, stage: str, source: str, obs: Tuple[Any, ...], label: str,
                         pred: Any, out: Outcome, tags: List[str], step: int = 0) -> Dict[str, Any]:
        rec = {
            "stage": stage,
            "source": source,
            "action": label,
            "state": list(obs),
            "step": step,
            "tags": tags,
            "predicted": {
                "accepted": bool(pred.accepted),
                "state": list(pred.state),
                "reward": pred.reward,
                "terminated": bool(pred.terminated),
                "invariants": list(pred.invariants),
            },
            "observed": {
                "accepted": bool(out.accepted),
                "state": list(out.state),
                "reward": out.reward,
                "terminated": bool(out.terminated),
                "invariants": list(out.invariants),
            },
        }
        self.contradictions.append(rec)
        self.contradicted_actions.add(label)
        return rec

    def _base_predict(self, state: Sequence[Any], label: str):
        if not isinstance(self.model, LearnedWorldModel):
            return None
        if label not in self.model.actions:
            return None
        try:
            out = self.model.step(tuple(state), label)
            err = getattr(out, "error", None)
            if err and err != "precondition false":
                return None
            return out
        except Exception:
            return None

    def probe_single(self, obs: Tuple[Any, ...], label: str, stage: str,
                     source: str) -> Optional[Dict[str, Any]]:
        if self.remaining() <= 0:
            return None
        bank = self.observation_bank.get(tuple(obs))
        if not bank:
            return None
        snap = bank[0]
        self.adapter.restore(snap)
        before = tuple(obs)
        pred = self._base_predict(before, label)
        out = self.adapter.execute(label)
        self.stage_actions[stage] = self.stage_actions.get(stage, 0) + 1
        self._record_actual(before, label, out, source)
        self._capture(out)
        mismatch = None
        if pred is not None:
            tags = self.compare(pred, out)
            if tags:
                mismatch = self._mismatch_record(stage, source, before, label, pred, out, tags, step=1)
        self.probe_log.append({"stage": stage, "source": source, "kind": "single",
                               "state": list(before), "actions": [label],
                               "mismatch": bool(mismatch)})
        return mismatch

    def probe_sequence(self, start_obs: Tuple[Any, ...], actions: Sequence[str], stage: str,
                       source: str, open_loop: bool = True,
                       max_steps: Optional[int] = None) -> Dict[str, Any]:
        """Execute a real action sequence, optionally comparing raw model open-loop.

        Model state is never resynchronized during open_loop comparison. Actual state
        always evolves independently; actual transitions are added as evidence.
        """
        bank = self.observation_bank.get(tuple(start_obs))
        if not bank:
            return {"executed": 0, "matched": 0, "complete": False, "mismatches": [],
                    "verified_prefix": 0, "reason": "no_snapshot"}
        self.adapter.restore(bank[0])
        actual_obs = tuple(start_obs)
        model_state = tuple(start_obs)
        matched = 0
        mismatches: List[Dict[str, Any]] = []
        executed = 0
        verified_prefix = 0
        prefix_ok = True
        seq = list(actions)
        if max_steps is not None:
            seq = seq[:max_steps]
        for i, label in enumerate(seq):
            if self.remaining() <= 0:
                break
            pred = None
            if open_loop:
                pred = self._base_predict(model_state, label)
            out = self.adapter.execute(label)
            executed += 1
            self.stage_actions[stage] = self.stage_actions.get(stage, 0) + 1
            self._record_actual(actual_obs, label, out, source)
            self._capture(out)
            if pred is not None:
                tags = self.compare(pred, out)
                if tags:
                    if prefix_ok:
                        prefix_ok = False
                    mismatches.append(self._mismatch_record(
                        stage, source, actual_obs, label, pred, out, tags, step=i + 1))
                else:
                    matched += 1
                    if prefix_ok:
                        verified_prefix += 1
                if pred.accepted:
                    model_state = tuple(pred.state)
                # On rejected prediction state stays; on mismatch continue open-loop
                # from predicted state, never from actual.
            elif pred is None and open_loop:
                # No model prediction available; no verified prefix can be claimed.
                prefix_ok = False
            actual_obs = tuple(out.state)
        entry = {
            "stage": stage, "source": source, "kind": "sequence",
            "start_state": list(start_obs), "actions": seq[:executed],
            "executed": executed, "matched": matched,
            "complete": bool(executed == len(seq) and matched == executed and executed > 0),
            "verified_prefix": verified_prefix,
            "mismatches": mismatches,
        }
        self.probe_log.append({k: v for k, v in entry.items() if k != "mismatches"}
                              | {"mismatch": bool(mismatches)})
        return entry


# ---------------------------------------------------------------------------
# Helpers: expression constants, dependencies, candidate generation
# ---------------------------------------------------------------------------

def _expr_constants(e: Any) -> Set[Any]:
    out: Set[Any] = set()
    if not isinstance(e, tuple) or not e:
        return out
    tag = e[0]
    if tag == "const":
        if isinstance(e[1], (int, float)) and not isinstance(e[1], bool):
            out.add(e[1])
        return out
    if tag in ("var", "param"):
        return out
    for x in e[1:]:
        if isinstance(x, tuple):
            out |= _expr_constants(x)
    return out


def _action_constants(model: Any, label: str) -> Set[int]:
    out: Set[int] = {0, 1}
    if not isinstance(model, LearnedWorldModel):
        return out
    rule = model.actions.get(label)
    if rule is None:
        return out
    vals = _expr_constants(rule.precondition)
    for ex in rule.effects.values():
        vals |= _expr_constants(ex)
    for c in vals:
        if float(c).is_integer():
            ci = int(c)
            out.update({ci, ci - 1, ci + 1})
    return out


def _state_is_boundary(state: Tuple[Any, ...], constants: Set[int]) -> bool:
    for v in state:
        if isinstance(v, bool):
            if v in (False, True):
                return True
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            if int(v) in constants:
                return True
    return False


def _alt_disagreement_candidates(model: Any, snapshots: Dict[Tuple[Any, ...], Any],
                                 limit: int = 40) -> List[Tuple[Tuple[Any, ...], str, str]]:
    if not isinstance(model, LearnedWorldModel):
        return []
    var_names = list(model.var_names)
    out: List[Tuple[Tuple[Any, ...], str, str]] = []
    seen: Set[Tuple[Tuple[Any, ...], str]] = set()
    for label, rule in sorted(model.actions.items()):
        pre = [rule.precondition] + list(rule.alternatives.get("__precondition__", []))
        for st in snapshots:
            if (st, label) in seen:
                continue
            env = {var_names[i]: st[i] for i in range(len(var_names))}
            vals = set()
            for c in pre:
                try:
                    vals.add(bool(E.evaluate(c, env)))
                except Exception:
                    pass
            if len(vals) > 1:
                out.append((st, label, "precondition_alternatives"))
                seen.add((st, label))
                if len(out) >= limit:
                    return out
        for target, alts in rule.alternatives.items():
            if target == "__precondition__" or not alts:
                continue
            base = rule.effects.get(target)
            if base is None:
                continue
            exprs = [base] + list(alts)
            for st in snapshots:
                if (st, label) in seen:
                    continue
                env = {var_names[i]: st[i] for i in range(len(var_names))}
                vals = set()
                for c in exprs:
                    try:
                        vals.add(repr(E.evaluate(c, env)))
                    except Exception:
                        pass
                if len(vals) > 1:
                    out.append((st, label, f"effect_alternatives:{target}"))
                    seen.add((st, label))
                    if len(out) >= limit:
                        return out
                    break
    return out


def _boundary_single_candidates(engine: ProbeEngine, limit: int = 80) -> List[Tuple[Tuple[Any, ...], str, str]]:
    model = engine.model
    snapshots = list(engine.observation_bank.keys())
    labels = list(engine.explorer.labels)
    cands: List[Tuple[float, Tuple[Any, ...], str, str]] = []
    # Alternatives first.
    for st, label, why in _alt_disagreement_candidates(model, {s: None for s in snapshots}, limit=limit):
        cands.append((100.0, st, label, why))
    for label in labels:
        consts = _action_constants(model, label)
        rule = model.actions.get(label) if isinstance(model, LearnedWorldModel) else None
        for st in snapshots:
            tried = (st, label) in engine.explorer.tried
            # Untried state-action pairs are high priority.
            score = 30.0 if not tried else 0.0
            if _state_is_boundary(st, consts):
                score += 12.0
            if rule is not None:
                # Prefer states where model predicts acceptance but untried, or
                # numeric coordinates near zero/cap constants.
                env = {f"v{i}": st[i] for i in range(len(st))}
                try:
                    if bool(E.evaluate(rule.precondition, env)):
                        score += 3.0
                except Exception:
                    pass
                if rule.has_unresolved_alternatives():
                    score += 5.0
            # Spread across states; deterministic tie-break via repr.
            cands.append((score, st, label, "boundary_or_untried"))
    cands.sort(key=lambda z: (-z[0], repr(z[1]), z[2]))
    out: List[Tuple[Tuple[Any, ...], str, str]] = []
    seen = set()
    for _, st, label, why in cands:
        if (st, label) in seen:
            continue
        seen.add((st, label))
        out.append((st, label, why))
        if len(out) >= limit:
            break
    return out


def _repeat_sequences(engine: ProbeEngine, limit: int = 30) -> List[Tuple[Tuple[Any, ...], List[str], str]]:
    snapshots = list(engine.observation_bank.keys())
    if not snapshots:
        return []
    labels = list(engine.explorer.labels)
    seqs: List[Tuple[Tuple[Any, ...], List[str], str]] = []
    # Repeated actions from initial and a few observed states: tests caps, boundaries,
    # counters and delayed state changes.
    chosen_states = [engine.explorer.initial_obs] + snapshots[: min(3, len(snapshots))]
    seen = set()
    for st in chosen_states:
        for label in labels:
            if (st, label) in seen:
                continue
            seen.add((st, label))
            k = 3
            if isinstance(engine.model, LearnedWorldModel):
                cs = [c for c in _action_constants(engine.model, label) if 1 <= c <= 5]
                if cs:
                    k = min(4, max(2, max(cs)))
            seqs.append((st, [label] * k, "repeated_action"))
            if len(seqs) >= limit:
                return seqs
    return seqs


def _dependency_pairs(engine: ProbeEngine) -> List[Tuple[str, str, str]]:
    model = engine.model
    labels = list(engine.explorer.labels)
    if not isinstance(model, LearnedWorldModel):
        return [(a, b, "no_model_pair") for a in labels for b in labels if a != b]
    reads: Dict[str, Set[str]] = {}
    writes: Dict[str, Set[str]] = {}
    derived = model.derived_rules
    derived_reads: Dict[str, Set[str]] = {k: set(E.variables(v)) for k, v in derived.items()}
    for label, rule in model.actions.items():
        rd = set(E.variables(rule.precondition))
        for ex in rule.effects.values():
            rd |= set(E.variables(ex))
        # A derived variable read by a rule depends on its inputs.
        for d in list(rd):
            if d in derived_reads:
                rd |= derived_reads[d]
        reads[label] = rd
        writes[label] = set(rule.effects.keys())
    pairs: List[Tuple[float, str, str, str]] = []
    for a in labels:
        for b in labels:
            if a == b:
                continue
            score = 0.0
            why = []
            if writes.get(a, set()) & reads.get(b, set()):
                score += 5.0; why.append("a_effect_feeds_b")
            if writes.get(b, set()) & reads.get(a, set()):
                score += 5.0; why.append("b_effect_feeds_a")
            if writes.get(a, set()) & writes.get(b, set()):
                score += 2.0; why.append("shared_write")
            if reads.get(a, set()) & reads.get(b, set()):
                score += 0.5; why.append("shared_read")
            if score > 0:
                pairs.append((score, a, b, "+".join(why)))
    pairs.sort(key=lambda z: (-z[0], z[1], z[2]))
    return [(a, b, why) for _, a, b, why in pairs]


def _cross_rule_sequences(engine: ProbeEngine, limit: int = 60) -> List[Tuple[Tuple[Any, ...], List[str], str]]:
    pairs = _dependency_pairs(engine)
    if not pairs:
        labels = list(engine.explorer.labels)
        pairs = [(a, b, "fallback_pair") for a in labels for b in labels if a != b]
    snapshots = [engine.explorer.initial_obs] + list(engine.observation_bank.keys())
    seqs: List[Tuple[Tuple[Any, ...], List[str], str]] = []
    seen = set()
    # Test action ordering and composition on each dependency pair; start from initial
    # and a rotating observed state.
    for i, (a, b, why) in enumerate(pairs):
        st = snapshots[i % max(1, len(snapshots))]
        patterns = [[a, b], [b, a], [a, a, b], [a, b, a]]
        for pat in patterns:
            key = (st, tuple(pat))
            if key in seen:
                continue
            seen.add(key)
            seqs.append((st, pat, f"dependency:{a}->{b}:{why}"))
            if len(seqs) >= limit:
                return seqs
    # Hidden-dependency challenge: if the same visible state was reached in multiple
    # full contexts, execute the same action from each context and compare outcomes.
    for obs, bank in sorted(engine.observation_bank.items(), key=lambda z: repr(z[0])):
        if len(bank) > 1:
            for label in engine.explorer.labels[:3]:
                seqs.append((obs, [label], f"multi_context:{len(bank)}_contexts"))
                if len(seqs) >= limit:
                    return seqs
    return seqs


def _whole_env_sequences(engine: ProbeEngine, seed: int, limit: int = 120) -> List[Tuple[Tuple[Any, ...], List[str], str]]:
    labels = list(engine.explorer.labels)
    snapshots = [engine.explorer.initial_obs] + list(engine.observation_bank.keys())
    if not labels:
        return []
    rng = random.Random(seed * 31337 + 7)
    seqs: List[Tuple[Tuple[Any, ...], List[str], str]] = []
    seen = set()

    def add(st, seq, why):
        key = (st, tuple(seq))
        if key in seen or not seq:
            return
        seen.add(key)
        seqs.append((st, seq, why))

    # 1. Repeated actions (boundaries/caps/cascading cumulative behavior).
    for label in labels:
        add(engine.explorer.initial_obs, [label] * 6, "stress:repeated")
        st = snapshots[len(seqs) % max(1, len(snapshots))]
        add(st, [label] * 4, "stress:repeated_from_state")
    # 2. Unusual action sequences: reverse, alternating, all-actions cycles.
    for i in range(min(8, len(snapshots))):
        st = snapshots[i % len(snapshots)]
        rev = list(reversed(labels))
        add(st, rev, "stress:reverse_alphabet")
        alt = [labels[j % len(labels)] for j in range(max(3, 2 * len(labels)))]
        add(st, alt, "stress:cyclic_alphabet")
        add(st, [labels[i % len(labels)], labels[(i + 1) % len(labels)]] * 3, "stress:alternating")
    # 3. Cascading/dependency patterns.
    for a, b, why in _dependency_pairs(engine)[:8]:
        st = snapshots[len(seqs) % max(1, len(snapshots))]
        add(st, [a, b, a, b], f"stress:cascade:{why}")
        add(st, [b, a, b, a], f"stress:cascade_reverse:{why}")
    # 4. Delayed/random unusual trajectories (nonalphabet order, repeated mixed patterns).
    for j in range(12):
        st = snapshots[(j * 5) % max(1, len(snapshots))]
        seq = [rng.choice(labels) for _ in range(rng.randint(4, 10))]
        add(st, seq, "stress:random_unusual")
    return seqs[:limit]


def _allocate(n: int, weights: Sequence[float]) -> List[int]:
    if n <= 0:
        return [0 for _ in weights]
    s = sum(weights)
    quotas = [n * w / s for w in weights]
    floors = [int(q) for q in quotas]
    rem = n - sum(floors)
    order = sorted(range(len(weights)), key=lambda i: (-(quotas[i] - floors[i]), i))
    for i in order[:rem]:
        floors[i] += 1
    return floors


# ---------------------------------------------------------------------------
# Status calculation and pipeline
# ---------------------------------------------------------------------------

def _rule_status(model: Any, store: EvidenceStore, labels: Sequence[str]) -> Tuple[Dict[str, str], Dict[str, str], Optional[str]]:
    status: Dict[str, str] = {}
    reasons: Dict[str, str] = {}
    fatal = None
    if isinstance(model, LearnedWorldModel):
        for u in model.unresolved:
            if u.startswith("reward:") or u.startswith("termination:"):
                fatal = "fatal_unresolved:" + u
    if not isinstance(model, LearnedWorldModel):
        for label in labels:
            status[label] = "INSUFFICIENT"
            reasons[label] = "no_learned_model"
        return status, reasons, fatal or "no_learned_model"
    by_label: Dict[str, List[Any]] = {l: [] for l in labels}
    for rec in store.records:
        if rec.action is not None and rec.action in by_label:
            by_label[rec.action].append(rec)
    unresolved_by_label: Set[str] = set()
    for u in model.unresolved:
        for label in labels:
            if u.startswith(f"precondition:{label}:") or u.startswith(f"effect:{label}:"):
                unresolved_by_label.add(label)
    for label in labels:
        recs = by_label.get(label, [])
        if label not in model.actions:
            status[label] = "INSUFFICIENT"; reasons[label] = "no_action_rule"; continue
        if not recs:
            status[label] = "INSUFFICIENT"; reasons[label] = "no_observed_transition"; continue
        if label in unresolved_by_label:
            status[label] = "INSUFFICIENT"; reasons[label] = "unresolved_synthesis"; continue
        bad = []
        for rec in recs:
            try:
                out = model.step(tuple(rec.before), label)
            except Exception as exc:
                bad.append(f"exception:{type(exc).__name__}")
                break
            if bool(out.accepted) != bool(rec.accepted):
                bad.append("acceptance"); break
            if tuple(out.state) != tuple(rec.after):
                bad.append("state"); break
            if out.reward != rec.reward:
                bad.append("reward"); break
            if bool(out.terminated) != bool(rec.terminated):
                bad.append("terminated"); break
            if tuple(out.invariants) != tuple(rec.invariants):
                bad.append("invariants"); break
        if bad:
            status[label] = "CONTRADICTED"
            reasons[label] = "model_mismatch_on_observed_evidence:" + ",".join(bad)
        else:
            status[label] = "SURVIVED"
            reasons[label] = "consistent_with_observed_and_probed_evidence"
    return status, reasons, fatal


def _make_gate(model: Any, config: str, store: EvidenceStore, labels: Sequence[str]) -> Tuple[GatedModel, Dict[str, str], Dict[str, str], Optional[str]]:
    if config == "A":
        if isinstance(model, LearnedWorldModel) and model.status != "UNKNOWN":
            st = {l: "SURVIVED" for l in labels if l in model.actions}
            rs = {l: "baseline_phase17_model" for l in labels}
            fatal = None
        else:
            st = {l: "INSUFFICIENT" for l in labels}
            rs = {l: "baseline_unknown" for l in labels}
            fatal = "baseline_unknown"
        return GatedModel(model, config, st, fatal), st, rs, fatal
    st, rs, fatal = _rule_status(model, store, labels)
    return GatedModel(model, config, st, fatal), st, rs, fatal


@dataclass
class ConstructionResult:
    config: str
    env_id: str
    budget: int
    model: Any
    gate: GatedModel
    rule_status: Dict[str, str]
    rule_reasons: Dict[str, str]
    model_status: str
    unresolved: List[str]
    discovery_seconds: float
    cpu_seconds: float
    stage_actions: Dict[str, int]
    counters: Dict[str, int]
    contradictions: List[Dict[str, Any]]
    probe_log: List[Dict[str, Any]]
    long_trajectory: Optional[Dict[str, Any]] = None
    fatal_reason: Optional[str] = None
    error: Optional[str] = None


def _check_budget(adapter: ObservedAdapter, budget: int) -> None:
    # Defensive guard: should never trigger because engine checks remaining().
    if adapter.counters.actions > budget:
        raise RuntimeError(f"action budget exceeded: {adapter.counters.actions}>{budget}")


def run_construction(config: str, env_id: str, world: BenchmarkWorld, budget: int,
                     seed: int = 2026) -> ConstructionResult:
    if config not in ("A", "B", "C", "D"):
        raise ValueError(config)
    t0 = time.perf_counter()
    c0 = time.process_time()

    if config == "A":
        adapter = ObservedAdapter(world)
        error = None
        try:
            res = discover_environment(
                adapter, env_id, seed=seed, action_budget=budget, max_states=160,
                exploration_strategy="hybrid", max_rounds=5,
                validation_trajectories=2, validation_steps=45, refine=True,
            )
            model = res.model
            store = res.store
            labels = list(res.explorer.labels)
            stage_actions = {
                "exploration": int(res.metrics.get("exploration_actions", 0)),
                "falsification": 0, "cross_rule": 0, "whole_environment": 0,
                "baseline_refinement": int(res.metrics.get("refinement_actions", 0)),
            }
            contradictions: List[Dict[str, Any]] = []
            probe_log: List[Dict[str, Any]] = []
            explorer = res.explorer
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            model = UnknownModel(env_id, f"exception:{error}")
            store = EvidenceStore(env_id)
            labels = list(world.labels())
            stage_actions = {"exploration": 0, "falsification": 0, "cross_rule": 0,
                             "whole_environment": 0, "baseline_refinement": 0}
            contradictions = []
            probe_log = []
            explorer = None
        gate, status, reasons, fatal = _make_gate(model, config, store, labels)
        _check_budget(adapter, budget)
        counters = adapter.counters.as_dict()
        return ConstructionResult(
            config=config, env_id=env_id, budget=budget, model=model, gate=gate,
            rule_status=status, rule_reasons=reasons,
            model_status=getattr(model, "status", "UNKNOWN"),
            unresolved=list(getattr(model, "unresolved", [])),
            discovery_seconds=time.perf_counter() - t0,
            cpu_seconds=time.process_time() - c0,
            stage_actions=stage_actions, counters=counters,
            contradictions=contradictions, probe_log=probe_log,
            fatal_reason=fatal, error=error,
        )

    # ---------------- B / C / D: shared Phase17 exploration + added mechanisms ----
    adapter = ObservedAdapter(world)
    store = EvidenceStore(env_id)
    explorer = Explorer(adapter, store, seed=seed)
    error = None
    contradictions: List[Dict[str, Any]] = []
    probe_log: List[Dict[str, Any]] = []
    long_trajectory = None
    engine = None
    try:
        explorer.initialize()
        explore_budget = max(0, int(budget * 0.5))
        explorer.explore(max_actions=explore_budget, max_states=160, strategy="hybrid")
        engine = ProbeEngine(adapter, store, explorer, None, budget, seed)
        engine.stage_actions = {
            "exploration": int(adapter.counters.actions),
            "falsification": 0, "cross_rule": 0, "whole_environment": 0,
        }
        engine.refresh_model()
        post = max(0, budget - adapter.counters.actions)
        if config == "B":
            alloc = _allocate(post, [1.0])
            stage_plan = [("falsification", alloc[0])]
        elif config == "C":
            alloc = _allocate(post, [0.5, 0.5])
            stage_plan = [("falsification", alloc[0]), ("cross_rule", alloc[1])]
        else:
            alloc = _allocate(post, [0.4, 0.3, 0.3])
            stage_plan = [("falsification", alloc[0]), ("cross_rule", alloc[1]),
                          ("whole_environment", alloc[2])]

        for stage, stage_budget in stage_plan:
            if stage_budget <= 0:
                continue
            stage_end = min(budget, adapter.counters.actions + stage_budget)
            if stage == "falsification":
                _run_falsification(engine, stage_end, stage)
            elif stage == "cross_rule":
                _run_cross_rule(engine, stage_end, stage)
            elif stage == "whole_environment":
                long_trajectory = _run_whole_environment(engine, stage_end, stage, seed)
            engine.refresh_model()

        model = engine.model
        labels = list(explorer.labels)
        gate, status, reasons, fatal = _make_gate(model, config, store, labels)
        contradictions = engine.contradictions
        probe_log = engine.probe_log
        stage_actions = dict(engine.stage_actions)
        counters = adapter.counters.as_dict()
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        model = engine.model if engine is not None else UnknownModel(env_id, f"exception:{error}")
        labels = list(explorer.labels)
        gate, status, reasons, fatal = _make_gate(model, config, store, labels)
        stage_actions = dict(engine.stage_actions) if engine is not None else {}
        contradictions = engine.contradictions if engine is not None else []
        probe_log = engine.probe_log if engine is not None else []
        counters = adapter.counters.as_dict()
    _check_budget(adapter, budget)
    return ConstructionResult(
        config=config, env_id=env_id, budget=budget, model=model, gate=gate,
        rule_status=status, rule_reasons=reasons,
        model_status=getattr(model, "status", "UNKNOWN"),
        unresolved=list(getattr(model, "unresolved", [])),
        discovery_seconds=time.perf_counter() - t0,
        cpu_seconds=time.process_time() - c0,
        stage_actions=stage_actions, counters=counters,
        contradictions=contradictions, probe_log=probe_log,
        long_trajectory=long_trajectory, fatal_reason=fatal, error=error,
    )


def _run_falsification(engine: ProbeEngine, stage_end: int, stage: str) -> None:
    # 1. Alternative-disagreement and boundary/untried single-state probes.
    cands = _boundary_single_candidates(engine, limit=160)
    for st, label, why in cands:
        if engine.actions_used() >= stage_end:
            return
        engine.probe_single(st, label, stage, f"falsification:{why}")
        if engine.contradictions and (st, label) in engine.explorer.tried:
            # Keep searching; fresh evidence is re-synthesized at stage end.
            pass
    # 2. Repeated-action boundary/exception sequences for rules.
    for st, seq, why in _repeat_sequences(engine, limit=40):
        if engine.actions_used() >= stage_end:
            return
        remaining = stage_end - engine.actions_used()
        engine.probe_sequence(st, seq, stage, f"falsification:{why}",
                              open_loop=True, max_steps=min(len(seq), remaining))


def _run_cross_rule(engine: ProbeEngine, stage_end: int, stage: str) -> None:
    # 1. Multi-context (same visible state, different hidden/history context) probes.
    #    Actually execute the same action from each snapshot and compare outcomes.
    for obs, bank in sorted(engine.observation_bank.items(), key=lambda z: repr(z[0])):
        if engine.actions_used() >= stage_end:
            return
        if len(bank) > 1:
            seen_outcomes = set()
            for snap in bank[:4]:
                if engine.actions_used() >= stage_end:
                    return
                # Use direct actual execution from this context; compare against model
                # prediction from the shared observation (same visible state).
                engine.adapter.restore(snap)
                before = tuple(obs)
                for label in engine.explorer.labels[:1]:
                    if engine.actions_used() >= stage_end:
                        return
                    pred = engine._base_predict(before, label)
                    out = engine.adapter.execute(label)
                    engine.stage_actions[stage] = engine.stage_actions.get(stage, 0) + 1
                    engine._record_actual(before, label, out, f"cross_rule:multi_context")
                    engine._capture(out)
                    seen_outcomes.add((out.accepted, out.state, out.reward))
                    if pred is not None:
                        tags = engine.compare(pred, out)
                        if tags:
                            engine._mismatch_record(stage, "cross_rule:multi_context", before,
                                                    label, pred, out, tags, step=1)
    # 2. Dependency/action-ordering/open-loop composition probes.
    for st, seq, why in _cross_rule_sequences(engine, limit=80):
        if engine.actions_used() >= stage_end:
            return
        remaining = stage_end - engine.actions_used()
        engine.probe_sequence(st, seq, stage, f"cross_rule:{why}",
                              open_loop=True, max_steps=min(len(seq), remaining))


def _run_whole_environment(engine: ProbeEngine, stage_end: int, stage: str, seed: int) -> Dict[str, Any]:
    # Reserve up to half of the remaining stage budget for an independent open-loop
    # long trajectory; first use short stress probes across repeated/unusual/cascade/
    # delayed patterns.
    start_actions = engine.actions_used()
    stage_budget = stage_end - start_actions
    short_cap = max(0, stage_budget - max(1, stage_budget // 2))
    seqs = _whole_env_sequences(engine, seed, limit=160)
    for st, seq, why in seqs:
        if engine.actions_used() - start_actions >= short_cap or engine.actions_used() >= stage_end:
            break
        remaining = min(len(seq), stage_end - engine.actions_used(),
                        short_cap - (engine.actions_used() - start_actions))
        if remaining <= 0:
            break
        engine.probe_sequence(st, seq, stage, f"whole_env:{why}",
                              open_loop=True, max_steps=remaining)
    # Independent long strict-open-loop trajectory from the initial observed state.
    labels = list(engine.explorer.labels)
    rng = random.Random(seed * 99991 + 13)
    remaining = stage_end - engine.actions_used()
    long_info = None
    if remaining > 0 and labels:
        # Deterministic unusual/cyclic policy, with some repeats, not benchmark-specific.
        seq = []
        cycle = list(labels)
        rng.shuffle(cycle)
        while len(seq) < remaining:
            if rng.random() < 0.35:
                seq.append(rng.choice(labels))
                seq.append(rng.choice(labels))
            else:
                seq.extend(cycle)
        seq = seq[:remaining]
        long_info = engine.probe_sequence(
            engine.explorer.initial_obs, seq, stage, "whole_env:independent_long_trajectory",
            open_loop=True, max_steps=remaining,
        )
        long_info["stage_budget"] = stage_budget
        long_info["long_trajectory_requested"] = remaining
        long_info["independent_real_observations"] = remaining
    return long_info or {"executed": 0, "verified_prefix": 0, "complete": False,
                         "mismatches": [], "reason": "no_budget_for_long_trajectory"}
