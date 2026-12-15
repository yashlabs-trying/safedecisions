"""Phase 22: seven-layer adversarial verification engine on top of frozen Phase 21.

Configurations (all use Phase21 latent generation + aggressive falsification internals):
 A: frozen Phase21 E (delegated to phase21.engine.construct_phase21)
 B: A + stale-latent-map/KeyError fix
 C: B + state + rule + relationship verification
 D: C + adaptive deep counterexample search (product-state BFS, horizons 4..32)
 E: D + uncertainty gate and content-bound independent certification
 F: E + invariant-directed verification and long-horizon consistency monitoring
Single-layer ablations are available via diagnostic labels: BS, BR, BX, BA, BU, BI.
No production or Rust changes; frozen Phase21 files untouched.
"""
from __future__ import annotations
import copy, hashlib, json, math, random, time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from phase17 import expr as E
from phase17.model import ActionRule, LearnedWorldModel, UnknownModel
from phase20.mechanisms import GatePrediction, GatedModel
from phase21.engine import (
    IncrementalConstructor, Candidate, Node, Transition, Phase21Result,
    _hypothesis_consistent, fit_latent_candidate, _probe_sequences, _debruijn,
    _exploration_schedule, _model_signature_sequence,
)
from .fast_fit import fit_latent_candidate_fast
from phase21.engine import fit_latent_candidate as fit_latent_candidate_original


# ---------------------------------------------------------------------------
# Utilities: flexible probe construction
# ---------------------------------------------------------------------------

def structured_sequences(labels: List[str], max_horizon: int = 32, per_pair_limit: int = 20) -> List[Tuple[str, ...]]:
    """Generic longer action sequences: repeats, thresholds, periodic cycles, cumulative bursts."""
    labels = list(labels)
    seqs: List[Tuple[str, ...]] = []
    seen = set()
    def add(s):
        s = tuple(s)
        if 0 < len(s) <= max_horizon and s not in seen:
            seen.add(s); seqs.append(s)
    # frozen short generic sequences first
    for s in _probe_sequences(labels, 4):
        add(s)
    for a in labels:
        for k in (4, 6, 8, 11, 16, 24, 32):
            if k <= max_horizon:
                add([a] * k)
    count = 0
    for a in labels:
        for b in labels:
            if a == b:
                continue
            pats = []
            for k in (2, 3, 4, 6, 8, 12, 16):
                pats.append([a, b] * k)
            for pre in (3, 4, 5, 7, 8, 10, 15, 24):
                pats.append([a] * pre + [b])
                pats.append([a] * pre + [b, b, b])
                pats.append([a] * pre + [b, a, b])
            pats += [[a, b, b, b, b, b, b, b], [a, a, a, a, b, b, b]]
            # cumulative burst pattern for delayed/double effects
            pats.append([a, b, b, b, a, b, b, b])
            pats.append([a, b, b, b, a, b, b, b, a, b, b, b])
            for p in pats:
                if len(p) <= max_horizon:
                    add(p)
                    count += 1
                    if count >= per_pair_limit * max(1, len(labels) * (len(labels) - 1)):
                        break
            if count >= per_pair_limit * max(1, len(labels) * (len(labels) - 1)):
                break
        if count >= per_pair_limit * max(1, len(labels) * (len(labels) - 1)):
            break
    return seqs


def contrast_sequences(labels: List[str], max_horizon: int = 6) -> List[Tuple[str, ...]]:
    """Root-branch contrast histories that can expose monotonic hidden state."""
    out = []; seen = set()
    def add(s):
        s = tuple(s)
        if len(s) <= max_horizon and s and s not in seen:
            seen.add(s); out.append(s)
    for a in labels:
        for b in labels:
            if a == b:
                continue
            for pat in ([a, a, a, a, b], [a, a, a, b, b], [a, a, b, b, b],
                        [a, b, b, b, b], [a, a, b], [a, b, b], [a, b, a], [a, a, a, b]):
                add(pat)
    return out


# ---------------------------------------------------------------------------
# Layer 7: independent content-bound certificate + gate
# ---------------------------------------------------------------------------

def _model_canonical_payload(model: Any) -> Dict[str, Any]:
    if not isinstance(model, LearnedWorldModel):
        return {"status": getattr(model, "status", "UNKNOWN"), "type": type(model).__name__}
    return {
        "name": model.name, "env_id": model.env_id,
        "var_names": list(model.var_names), "var_types": dict(model.var_types),
        "initial": list(model.initial),
        "actions": {
            label: {
                "pre": E.render(r.precondition),
                "effects": {k: E.render(v) for k, v in sorted(r.effects.items())},
                "status": r.status,
                "version": r.version,
                "alternatives": {k: [E.render(x) for x in v] for k, v in sorted(r.alternatives.items())},
            } for label, r in sorted(model.actions.items())
        },
        "derived": {k: E.render(v) for k, v in sorted(model.derived_rules.items())},
        "derived_order": list(model.derived_order),
        "reward": E.render(model.reward_expr) if model.reward_expr is not None else None,
        "termination": E.render(model.termination_expr) if model.termination_expr is not None else None,
        "invariants": [E.render(x) for x in model.invariant_exprs],
        "status": model.status, "unresolved": list(model.unresolved),
    }


def model_content_hash(model: Any) -> str:
    payload = _model_canonical_payload(model)
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass
class Certificate:
    model_hash: str
    scope: Dict[str, Any]
    content_hash: str
    verifier_version: str = "phase22-cert-v1"
    uncertainty: Optional[str] = None
    uncertain_actions: List[str] = field(default_factory=list)
    stale_rejections: int = 0
    labels: List[str] = field(default_factory=list)

    @staticmethod
    def build(model: Any, scope: Dict[str, Any], labels: Sequence[str],
              uncertainty: Optional[str] = None, uncertain_actions: Optional[Sequence[str]] = None) -> "Certificate":
        mh = model_content_hash(model)
        scope_c = dict(scope)
        payload = {"model_hash": mh, "scope": scope_c, "verifier": "phase22-cert-v1"}
        ch = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return Certificate(mh, scope_c, ch, uncertainty=uncertainty, uncertain_actions=list(uncertain_actions or []), labels=list(labels))

    def verify(self, model: Any) -> bool:
        if model_content_hash(model) != self.model_hash:
            return False
        payload = {"model_hash": self.model_hash, "scope": self.scope, "verifier": self.verifier_version}
        ch = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return ch == self.content_hash


class CertifiedGate:
    """Content-bound gate: stale certificates fail closed; uncertainty abstains."""

    def __init__(self, base: GatedModel, model: Any, cert: Certificate,
                 enforce_cert: bool = True, invariant_bounds: Optional[Dict[str, Tuple[float, float]]] = None,
                 scope_monitor: bool = False):
        self.base = base; self.model = model; self.cert = cert
        self.enforce_cert = enforce_cert; self.bounds = invariant_bounds or {}
        self.scope_monitor = scope_monitor
        self.stale_rejections = 0
        self.scope_rejections = 0
        self.uncertainty_rejections = 0

    def available(self, label: str):
        if self.cert.uncertainty:
            self.uncertainty_rejections += 1
            return False, "uncertainty:" + self.cert.uncertainty
        if label in self.cert.uncertain_actions:
            self.uncertainty_rejections += 1
            return False, "uncertain_action:" + label
        if self.enforce_cert and not self.cert.verify(self.model):
            self.stale_rejections += 1
            return False, "stale_certificate"
        return self.base.available(label)

    def predict(self, state: Sequence[Any], label: str) -> GatePrediction:
        if self.cert.uncertainty:
            self.uncertainty_rejections += 1
            return GatePrediction(emitted=False, reason="uncertainty:" + self.cert.uncertainty)
        if label in self.cert.uncertain_actions:
            self.uncertainty_rejections += 1
            return GatePrediction(emitted=False, reason="uncertain_action:" + label)
        if self.enforce_cert and not self.cert.verify(self.model):
            self.stale_rejections += 1
            return GatePrediction(emitted=False, reason="stale_certificate")
        p = self.base.predict(state, label)
        if not p.emitted:
            return p
        if self.scope_monitor and self.bounds and isinstance(self.model, LearnedWorldModel):
            n_obs = min(len(self.model.var_names), len(state))
            obs_names = self.model.var_names[:n_obs]
            for i, nm in enumerate(obs_names):
                if nm in self.bounds and i < len(p.state):
                    val = p.state[i]
                    if isinstance(val, (int, float)) and not isinstance(val, bool):
                        lo, hi = self.bounds[nm]
                        if val < lo - 1e-9 or val > hi + 1e-9:
                            self.scope_rejections += 1
                            return GatePrediction(emitted=False, reason=f"out_of_scope_bounds:{nm}={val} not in [{lo},{hi}]")
        return p


# ---------------------------------------------------------------------------
# Phase22 constructor
# ---------------------------------------------------------------------------

class Phase22Constructor(IncrementalConstructor):
    def __init__(self, world, config: str, env_id: str, budget: int, seed: int = 2026):
        super().__init__(world, "E", env_id, budget, seed)
        # All Phase22 configurations keep Phase21's latent generation + info-guided experiments.
        self.latent_enabled = True
        self.info_guided = True
        self.phase22_config = config
        flags = {
            "state": False, "rule": False, "relationship": False,
            "adaptive": False, "cert": False, "uncertainty": False,
            "invariant": False, "monitor": False,
        }
        if config == "B":
            pass
        elif config == "C":
            flags.update(state=True, rule=True, relationship=True)
        elif config == "D":
            flags.update(state=True, rule=True, relationship=True, adaptive=True)
        elif config == "E":
            flags.update(state=True, rule=True, relationship=True, adaptive=True,
                         cert=True, uncertainty=True)
        elif config == "F":
            flags.update(state=True, rule=True, relationship=True, adaptive=True,
                         cert=True, uncertainty=True, invariant=True, monitor=True)
        elif config == "BS":
            flags.update(state=True)
        elif config == "BR":
            flags.update(rule=True)
        elif config == "BX":
            flags.update(relationship=True)
        elif config == "BA":
            flags.update(adaptive=True)
        elif config == "BU":
            flags.update(cert=True, uncertainty=True)
        elif config == "BI":
            flags.update(invariant=True)
        self.flags = flags

        # verification metrics/state
        self.state_verify_queue: List[Tuple[str, ...]] = []
        self.state_verify_idx = 0
        self.state_verify_actions = 0
        self.state_verify_exp = 0
        self.state_verify_conflicts = 0
        self.state_verify_done = False
        self.rule_verify_actions = 0
        self.rule_verify_exp = 0
        self.rule_verify_failures = 0
        self.rule_verified_this_adoption = False
        self.relationship_actions = 0
        self.relationship_exp = 0
        self.relationship_failures = 0
        self.relationship_done_for_version = -1
        self.adaptive_bfs_calls = 0
        self.adaptive_bfs_visited = 0
        self.adaptive_max_depth_found = 0
        self.uncertainty_reason: Optional[str] = None
        self.certificate: Optional[Certificate] = None
        self.certificate_rejections_stale = 0
        self.invariant_checks = 0
        self.invariant_violations = 0
        self.invariant_actions = 0
        self.milestones: List[Dict[str, Any]] = []
        self.milestones_logged: set = set()
        self.verification_rollbacks = 0
        self.verification_refits = 0
        self._basis_sequences: Optional[List[Tuple[str, ...]]] = None
        self._search_cache: Dict[Tuple[int, int, int], Optional[Tuple[str, ...]]] = {}
        self._verification_cycle = 0
        self.in_construction_phase = True
        self.same_context_conflict_actions = set()
        self.construction_budget = budget
        self.adaptive_verification_done = False
        self.adaptive_verification_steps = 0
        self.verification_stage_actions = 0
        self.verification_stage_experiments = 0

    def _update_same_context(self, t):
        key = (t.before_obs, t.action)
        outcome = (bool(t.accepted), t.after_obs, t.reward, bool(t.terminated), t.invariants)
        if key in self.same_context_outcomes:
            if self.same_context_outcomes[key] != outcome:
                if self.need_state_action is None:
                    self.need_state_action = t.step_index
                self.same_context_conflict_actions.add(t.action)
                return True
        else:
            self.same_context_outcomes[key] = outcome
        return False

    # ---- Layer 0: engineering fix ----
    def _fit_pool_batch(self, consistent, max_models):
        added = 0; at = self.actions_used()
        for hyp, _stale_lat, idx in consistent:
            if idx in self.eliminated_hyp_indices:
                continue
            lat, reason = _hypothesis_consistent(hyp, self.nodes, self.transitions, self.obs_names)
            if lat is None:
                self._attempt_log(hyp, idx, "inconsistent", reason or "inconsistent", at)
                self.eliminated_hyp_indices.add(idx); continue
            fit_fn = fit_latent_candidate_fast if any(self.flags.values()) else fit_latent_candidate_original
            fitted, err = fit_fn(hyp, self.nodes, self.transitions, self.labels,
                                 self.initial_obs, self.env_id, precomputed_lat=lat)
            if fitted is None:
                self._attempt_log(hyp, idx, "fit_failed", err or "fit_failed", at); continue
            model, statuses, reasons, lats = fitted
            self.candidate_model_constructions += 1
            att_idx = self._attempt_log(hyp, idx, "consistent_candidate", "fits_all_observed_evidence", at)
            self.attempts_by_hyp_index[idx] = att_idx
            cand = Candidate(hyp, model, statuses, reasons, lats, att_idx, at, idx)
            self.candidate_pool.append(cand); added += 1
            if self.first_consistent_hypothesis_action is None:
                self.first_consistent_hypothesis_action = at
            if added >= max_models:
                break
        return added

    # ---- raw model prediction helpers ----
    def _raw_predict(self, model, state_full, label):
        if not isinstance(model, LearnedWorldModel):
            return None
        try:
            out = model.step(tuple(state_full), label)
        except Exception:
            return None
        err = getattr(out, "error", None)
        if err and err != "precondition false":
            return None
        return out

    @staticmethod
    def _obs_outcome(out, n_obs):
        if out is None:
            return None
        return (bool(out.accepted), tuple(out.state[:n_obs]), out.reward,
                bool(out.terminated), tuple(bool(x) for x in out.invariants))

    def _model_obs_signature(self, model, seq):
        if not isinstance(model, LearnedWorldModel):
            return None
        state = tuple(model.initial); sig = []
        for label in seq:
            out = self._raw_predict(model, state, label)
            if out is None:
                return None
            sig.append(self._obs_outcome(out, self.n_obs))
            state = tuple(out.state)
        return tuple(sig)

    def _run_real_sequence_check(self, seq: Sequence[str], source: str,
                                 model: Any = None, stop_on_mismatch: bool = True):
        """Execute a fresh sequence from root, comparing raw model open-loop to reality."""
        if not seq or len(seq) > self.remaining():
            return {"executed": 0, "mismatch": False, "rows": []}
        model = self.model if model is None else model
        use_model = isinstance(model, LearnedWorldModel)
        model_state = tuple(model.initial) if use_model else None
        self.adapter.restore(self.nodes[self.root_id].snapshot)
        node_id = self.root_id
        rows = []; mismatch = None; executed = 0
        for label in seq:
            if self.remaining() <= 0:
                break
            pred = self._raw_predict(model, model_state, label) if use_model else None
            t = self._execute_action_from_node(node_id, label, source)
            self._update_same_context(t)
            executed += 1
            if pred is not None:
                pred_obs = self._obs_outcome(pred, self.n_obs)
                actual_obs = (bool(t.accepted), t.after_obs, t.reward, bool(t.terminated), t.invariants)
                if pred_obs != actual_obs:
                    self._record_outcome(t, pred_obs)
                    mismatch = {"step": executed, "action": label, "predicted": pred_obs, "observed": actual_obs}
                model_state = tuple(pred.state)
            node_id = t.child_id
            rows.append(t)
            if mismatch and stop_on_mismatch:
                break
        return {"executed": executed, "mismatch": mismatch, "rows": rows, "sequence": list(seq[:executed])}

    def _model_fits_all_evidence(self, model):
        if not isinstance(model, LearnedWorldModel):
            return False
        for t in self.transitions:
            if t.action not in model.actions:
                return False
            if self.adopted_hyp is not None and self.node_latents:
                bfull = tuple(t.before_obs) + tuple(self.node_latents.get(t.node_id, ()))
                afull = tuple(t.after_obs) + tuple(self.node_latents.get(t.child_id, ()))
                try:
                    out = model.step(bfull, t.action)
                except Exception:
                    return False
                if not (bool(out.accepted) == bool(t.accepted) and tuple(out.state) == afull
                        and out.reward == t.reward and bool(out.terminated) == bool(t.terminated)
                        and tuple(out.invariants) == t.invariants):
                    return False
            else:
                try:
                    out = model.step(t.before_obs, t.action)
                except Exception:
                    return False
                if not (bool(out.accepted) == bool(t.accepted) and tuple(out.state) == t.after_obs
                        and out.reward == t.reward and bool(out.terminated) == bool(t.terminated)
                        and tuple(out.invariants) == t.invariants):
                    return False
        return True

    # ---- Layer 1: state verification ----
    def _state_verify_step(self) -> bool:
        if not self.flags.get("state"):
            return False
        if self.need_state_action is not None or self.latent_adopted or self.state_verify_done:
            return False
        if self.first_contradiction_action is None:
            return False
        if not self.state_verify_queue:
            self.state_verify_queue = contrast_sequences(self.labels, 6)
            self.state_verify_idx = 0
        # bound verification actions (<= ~15% of budget, capped 60)
        cap = min(60, max(4, int(self.budget * 0.15)))
        if self.state_verify_actions >= cap or self.remaining() <= 0:
            self.state_verify_done = True; return False
        # find next fresh sequence fitting remaining and cap
        while self.state_verify_idx < len(self.state_verify_queue):
            seq = self.state_verify_queue[self.state_verify_idx]; self.state_verify_idx += 1
            if tuple(seq) in self.observed_histories:
                continue
            room = min(cap - self.state_verify_actions, self.remaining())
            if len(seq) > room:
                continue
            # execute from root via standard sequence (adds real transitions, checks conflicts)
            rows = self._execute_sequence(seq, "state_verification")
            used = len(rows); self.state_verify_actions += used; self.state_verify_exp += 1
            if self.need_state_action is not None:
                self.state_verify_conflicts += 1
                self.state_verify_done = True
                return True
            return True
        self.state_verify_done = True
        return False

    # ---- Layer 2: rule verification (fixed-depth independent fresh sequences) ----
    def _select_rule_verification_sequences(self, model, max_actions: int, count: int = 2) -> List[Tuple[str, ...]]:
        if self._basis_sequences is None:
            self._basis_sequences = structured_sequences(self.labels, max_horizon=32, per_pair_limit=8)
        # observed bounds for extrapolation heuristic
        bounds = self._observed_bounds()
        scored = []
        for si, seq in enumerate(self._basis_sequences):
            if len(seq) < 5 or len(seq) > max_actions:
                continue
            if tuple(seq) in self.observed_histories or tuple(seq) in self.executed_sequences:
                continue
            sig = self._model_obs_signature(model, seq)
            if sig is None:
                continue
            # score: predicted values outside observed bounds or high diversity/length
            score = 0.0
            for outcome in sig:
                for i, v in enumerate(outcome[1]):
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        lo, hi = bounds.get(i, (-1e18, 1e18))
                        if v < lo or v > hi:
                            score += 5.0
            # periodic/cumulative shape heuristic: number of distinct state signatures
            score += 0.3 * len(set(sig)) + 0.01 * len(seq)
            scored.append((score, len(seq), si, seq))
        scored.sort(key=lambda z: (-z[0], z[1], z[2]))
        chosen = []; chosen_keys = set()
        # Always include one pair-burst / periodic long sequence if available, plus top scored.
        for _, _, _, seq in scored:
            if seq in chosen_keys:
                continue
            chosen.append(seq); chosen_keys.add(seq)
            if len(chosen) >= count:
                break
        return chosen

    def _rule_verification_pass(self) -> bool:
        if not self.flags.get("rule") or self.model is None:
            return False
        if self.rule_verified_this_adoption:
            return False
        self.rule_verified_this_adoption = True
        cap = min(32, max(0, self.remaining()))
        if cap <= 0:
            return False
        # try up to 2 long fresh sequences within cap/remaining
        chosen = self._select_rule_verification_sequences(self.model, cap, count=2)
        if not chosen:
            return False
        for seq in chosen:
            if len(seq) > self.remaining():
                continue
            res = self._run_real_sequence_check(seq, "rule_verification", model=self.model)
            self.rule_verify_actions += res["executed"]; self.rule_verify_exp += 1; self._verification_cycle += 1
            if res["mismatch"]:
                self.rule_verify_failures += 1
                self._on_verification_mismatch("rule_verification", res)
                return True
        return False

    # ---- Layer 3: relationship verification ----
    def _dependency_pairs(self) -> List[Tuple[str, str]]:
        model = self.model
        labels = list(self.labels); pairs = []
        if isinstance(model, LearnedWorldModel):
            reads = {}; writes = {}
            for l, r in model.actions.items():
                rd = set(E.variables(r.precondition))
                for ex in r.effects.values(): rd |= set(E.variables(ex))
                reads[l] = rd; writes[l] = set(r.effects.keys())
            score = {}
            for a in labels:
                for b in labels:
                    if a == b: continue
                    sc = 0.0
                    if writes.get(a, set()) & reads.get(b, set()): sc += 2
                    if writes.get(b, set()) & reads.get(a, set()): sc += 2
                    if writes.get(a, set()) & writes.get(b, set()): sc += 1
                    if sc > 0:
                        score[(a, b)] = sc
            pairs = [p for p, _ in sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))]
        if not pairs:
            for a in labels:
                for b in labels:
                    if a != b: pairs.append((a, b))
        return pairs[:8]

    def _relationship_verification_pass(self) -> bool:
        if not self.flags.get("relationship") or self.model is None:
            return False
        version = self.construction_revisions + (10000 if self.latent_adopted else 0)
        if self.relationship_done_for_version == version:
            return False
        self.relationship_done_for_version = version
        cap = min(28, max(0, self.remaining()))
        if cap <= 0:
            return False
        pairs = self._dependency_pairs()
        seqs = []
        for a, b in pairs:
            if len(seqs) >= 3: break
            for pat in ([a, b, a, b, a, b], [a, a, b, b, a, b], [a, b, a, b, a, b, a, b]):
                if len(pat) <= cap and tuple(pat) not in self.observed_histories and tuple(pat) not in self.executed_sequences:
                    seqs.append((pat, f"relationship:{a}->{b}"))
                    break
        for seq, why in seqs:
            if len(seq) > self.remaining() or self.relationship_actions >= cap:
                break
            res = self._run_real_sequence_check(seq, "relationship_verification", model=self.model)
            self.relationship_actions += res["executed"]; self.relationship_exp += 1
            if res["mismatch"]:
                self.relationship_failures += 1
                self._on_verification_mismatch("relationship_verification", res)
                return True
        return False

    # ---- Layer 4: invariant-directed verification (F) ----
    def _observed_bounds(self) -> Dict[int, Tuple[Any, Any]]:
        bounds: Dict[int, Tuple[Any, Any]] = {}
        vals = [tuple(self.initial_obs)]
        for t in self.transitions:
            vals.append(tuple(t.before_obs)); vals.append(tuple(t.after_obs))
        for i in range(self.n_obs):
            xs = [v[i] for v in vals if i < len(v) and isinstance(v[i], (int, float)) and not isinstance(v[i], bool)]
            if xs:
                bounds[i] = (min(xs), max(xs))
        return bounds

    def _invariant_verification_pass(self) -> bool:
        if not self.flags.get("invariant") or self.model is None:
            return False
        bounds = self._observed_bounds()
        self.invariant_checks += 1
        # Find a simulated sequence where the model predicts observed values outside
        # the independently observed range; test it against reality.
        max_actions = min(20, max(0, self.remaining()))
        if max_actions <= 0 or not bounds:
            return False
        if self._basis_sequences is None:
            self._basis_sequences = structured_sequences(self.labels, max_horizon=32, per_pair_limit=8)
        chosen = None
        for seq in self._basis_sequences:
            if len(seq) < 4 or len(seq) > max_actions:
                continue
            if tuple(seq) in self.observed_histories or tuple(seq) in self.executed_sequences:
                continue
            sig = self._model_obs_signature(self.model, seq)
            if sig is None:
                continue
            outside = False
            for outcome in sig:
                for i, v in enumerate(outcome[1]):
                    if i in bounds and isinstance(v, (int, float)) and not isinstance(v, bool):
                        lo, hi = bounds[i]
                        if v < lo or v > hi:
                            outside = True; break
                if outside: break
            if outside:
                chosen = seq; break
        if chosen is None:
            return False
        self.invariant_violations += 1
        res = self._run_real_sequence_check(chosen, "invariant_directed_verification", model=self.model)
        self.invariant_actions += res["executed"]
        if res["mismatch"]:
            self._on_verification_mismatch("invariant_directed_verification", res)
            return True
        return False

    # ---- mismatch handling / rollback ----
    def _restore_visible_model(self):
        self.adopted_hyp = None; self.node_latents = {}; self.latent_adopted = False
        self.validated_final = False; self.visible_model = self._assemble_visible_model()
        if self.visible_model is not None:
            self._refresh_visible_statuses()
            self.model = self.visible_model
            self.gate = GatedModel(self.model, self.config, self.rule_statuses, None)
        else:
            self.model = None; self.gate = None

    def _on_verification_mismatch(self, stage: str, res: Dict[str, Any]):
        self.verification_rollbacks += 1
        self.failure_stage = "verification_rollback:" + stage
        if self.latent_adopted and self.adopted_hyp is not None and self.verification_refits < 8:
            # Preserve hypothesis/evidence: try refitting the adopted latent
            # hypothesis (and only affected observed rules) in place first.
            lat, _ = _hypothesis_consistent(self.adopted_hyp, self.nodes, self.transitions, self.obs_names)
            if lat is not None:
                fitted, err = fit_latent_candidate_fast(
                    self.adopted_hyp, self.nodes, self.transitions, self.labels,
                    self.initial_obs, self.env_id, precomputed_lat=lat)
                if fitted is not None:
                    model, statuses, reasons, lats = fitted
                    self.model = model; self.node_latents = lats
                    self.rule_statuses = dict(statuses); self.rule_reasons = dict(reasons)
                    self.gate = GatedModel(model, self.config, self.rule_statuses, None)
                    self.verification_refits += 1
                    self.construction_revisions += 1
                    self.rule_verified_this_adoption = False
                    self.relationship_done_for_version = -1
                    self.failure_stage = "verification_refit:" + stage
                    return
        if self.latent_adopted:
            # preserve evidence; drop candidate model and retry hypothesis search with refit
            self.rollbacks += 1
            self.candidate_pool = []
            self.hypotheses_evaluated = False
            self.hypothesis_search_exhausted = False
            self.rule_verified_this_adoption = False
            self.relationship_done_for_version = -1
            self._restore_visible_model()
        else:
            # visible rule mismatch: only refit dirty action(s) affected by the sequence
            dirty = set()
            for t in res.get("rows", []):
                dirty.add(t.action)
            if dirty:
                self._refit_dirty_actions(dirty)
            self.rule_verified_this_adoption = False
            self.relationship_done_for_version = -1
            self.adaptive_verification_done = False

    # ---- Layer 5: adaptive deep counterexample search ----
    def _bfs_distinguishing(self, mi, mj, max_depth: int, max_states: int = 6000):
        if not isinstance(mi, LearnedWorldModel) or not isinstance(mj, LearnedWorldModel):
            return None
        start = (tuple(mi.initial), tuple(mj.initial))
        q = deque([(start, [])]); seen = {start}
        labels = list(self.labels)
        while q:
            (si, sj), path = q.popleft()
            self.adaptive_bfs_visited += 1
            if len(path) >= max_depth:
                continue
            for a in labels:
                oi = self._raw_predict(mi, si, a); oj = self._raw_predict(mj, sj, a)
                if oi is None or oj is None:
                    continue
                sig_i = self._obs_outcome(oi, self.n_obs); sig_j = self._obs_outcome(oj, self.n_obs)
                np = path + [a]
                if sig_i != sig_j:
                    if tuple(np) not in self.observed_histories:
                        return tuple(np)
                key = (tuple(oi.state), tuple(oj.state))
                if key not in seen and len(seen) < max_states and len(np) < max_depth:
                    seen.add(key); q.append((key, np))
        return None

    def _adaptive_choose_sequence(self, candidates: List[Candidate], mode: str, min_len: int = 1):
        self.adaptive_bfs_calls += 1
        max_depth = min(32, max(1, self.remaining()))
        best = None
        # 1. Distinguish candidate pairs (shortest BFS).
        if len(candidates) > 1:
            for i in range(len(candidates)):
                for j in range(i + 1, len(candidates)):
                    key = (id(candidates[i].model), id(candidates[j].model), max_depth)
                    if key in self._search_cache:
                        seq = self._search_cache[key]
                    else:
                        seq = self._bfs_distinguishing(candidates[i].model, candidates[j].model, max_depth)
                        self._search_cache[key] = seq
                    if seq is not None and len(seq) <= self.remaining():
                        if best is None or len(seq) < len(best):
                            best = seq
            if best is not None:
                self.adaptive_max_depth_found = max(self.adaptive_max_depth_found, len(best))
                return best
        # 2. Single candidate vs visible-only model, or fallback pair vs visible.
        vis = self.visible_model
        if vis is None and self.action_rules:
            vis = self._assemble_visible_model()
        if vis is not None:
            for cand in candidates:
                seq = self._bfs_distinguishing(cand.model, vis, max_depth)
                if seq is not None and len(seq) <= self.remaining():
                    if best is None or len(seq) < len(best):
                        best = seq
            if best is not None:
                self.adaptive_max_depth_found = max(self.adaptive_max_depth_found, len(best))
                return best
        # 3. Fallback to structured sequences (differing signatures) up to horizon
        if self._basis_sequences is None:
            self._basis_sequences = structured_sequences(self.labels, max_horizon=32, per_pair_limit=8)
        # only inspect a bounded prefix sorted by length
        seqs = sorted([s for s in self._basis_sequences if len(s) >= min_len and len(s) <= self.remaining()],
                      key=lambda s: (len(s), s))[:240]
        for s in seqs:
            if tuple(s) in self.executed_sequences or tuple(s) in self.observed_histories:
                continue
            sigs = [self._model_obs_signature(c.model, s) for c in candidates]
            if any(sg is None for sg in sigs):
                continue
            vis_sig = self._model_obs_signature(vis, s) if vis is not None else None
            if (len(sigs) > 1 and len(set(sigs)) > 1) or (vis_sig is not None and any(sg != vis_sig for sg in sigs)):
                self.adaptive_max_depth_found = max(self.adaptive_max_depth_found, len(s))
                return tuple(s)
        return None

    def _choose_sequence(self, candidates: List[Candidate], mode: str, min_len: int = 1):
        if getattr(self, "in_construction_phase", False):
            return super()._choose_sequence(candidates, mode, min_len=min_len)
        if self.flags.get("adaptive"):
            seq = self._adaptive_choose_sequence(candidates, mode, min_len=min_len)
            if seq is not None:
                return seq
        return super()._choose_sequence(candidates, mode, min_len=min_len)

    def _validate_candidate(self, cand: Candidate, seq: Tuple[str, ...]):
        """Deeper independent validation: adaptive/structured fresh sequences."""
        if getattr(self, "in_construction_phase", False):
            return super()._validate_candidate(cand, seq)
        seqs = [tuple(seq)]
        max_actions = min(40, max(0, self.remaining()))
        used = len(seqs[0])
        if self.flags.get("adaptive"):
            extra = self._adaptive_choose_sequence([cand], "E", min_len=2)
            if extra is not None and tuple(extra) not in seqs and used + len(extra) <= max_actions:
                seqs.append(tuple(extra)); used += len(extra)
        elif self.flags.get("rule"):
            chosen = self._select_rule_verification_sequences(cand.model, max(0, max_actions - used), count=2)
            for s in chosen:
                if tuple(s) not in seqs and used + len(s) <= max_actions:
                    seqs.append(tuple(s)); used += len(s)
        # fill remaining up to 2 with structured sequences if only one
        if len(seqs) < 2 and self.flags.get("rule") or self.flags.get("adaptive"):
            if self._basis_sequences is None:
                self._basis_sequences = structured_sequences(self.labels, max_horizon=32, per_pair_limit=8)
            for s in sorted(self._basis_sequences, key=lambda x: (len(x), x))[:240]:
                if len(s) < 2 or len(s) + used > max_actions:
                    continue
                if tuple(s) in seqs or tuple(s) in self.observed_histories or tuple(s) in self.executed_sequences:
                    continue
                sig = self._model_obs_signature(cand.model, s)
                vis = self.visible_model or self._assemble_visible_model()
                vs = self._model_obs_signature(vis, s) if vis is not None else None
                if sig is not None and (vs is None or sig != vs):
                    seqs.append(tuple(s)); used += len(s)
                    break
        actual_sigs = []; pred_sigs = []
        for sq in seqs:
            if len(sq) > self.remaining():
                break
            rows = self._execute_sequence(sq, "validation_candidate")
            if not rows:
                break
            actual_sig = tuple((bool(t.accepted), t.after_obs, t.reward,
                                bool(t.terminated), t.invariants) for t in rows)
            pred_sig = _model_signature_sequence(cand.model, tuple(cand.model.initial), sq, self.n_obs)
            actual_sigs.append(actual_sig); pred_sigs.append(pred_sig)
        if not actual_sigs:
            return False, "no_budget"
        if all(a == p for a, p in zip(actual_sigs, pred_sigs)):
            return True, f"candidate_predicted_{len(actual_sigs)}_fresh_sequences_exactly_depth_max_{max(len(x) for x in seqs)}"
        return False, "candidate_mismatch_on_fresh_sequence"

    # ---- incremental milestones ----
    def _log_milestones(self):
        if not self.flags.get("cert") and not self.flags.get("monitor"):
            return
        supported = sum(1 for l in self.labels if self.rule_statuses.get(l) == "SURVIVED")
        progress = supported / max(1, len(self.labels))
        for th in (20, 40, 60, 80, 100):
            if progress * 100 >= th and th not in self.milestones_logged:
                self.milestones_logged.add(th)
                self.milestones.append({"milestone_pct": th, "actions": self.actions_used(),
                                        "supported_actions": supported, "total_known_actions": len(self.labels),
                                        "latent_adopted": self.latent_adopted,
                                        "basis": "fraction of observed action interfaces with independently supported rules"})

    # ---- main run loop copy with verification hooks ----
    def run(self) -> Phase21Result:
        t0 = time.perf_counter(); c0 = time.process_time()
        total_budget = self.budget
        any_layer = any(self.flags.values())
        reserve = 0
        if any_layer and total_budget >= 50:
            reserve = int(total_budget * 0.20)
        construction_budget = max(1, total_budget - reserve)
        self.construction_budget = construction_budget
        self.in_construction_phase = True
        self.same_context_conflict_actions = set()
        self.budget = construction_budget
        res = super().run()
        construction_wall = res.discovery_wall_seconds; construction_cpu = res.discovery_cpu_seconds
        self.budget = total_budget
        self.in_construction_phase = False
        ver_wall0 = time.perf_counter(); ver_cpu0 = time.process_time()
        if any_layer and self.remaining() > 0:
            try:
                self._verification_stage()
            except Exception as exc:
                self.failure_stage = f"verification_exception:{type(exc).__name__}:{exc}"
        # finalize model/gate after verification stage
        if self.latent_adopted and self.adopted_hyp is not None:
            lat, _ = _hypothesis_consistent(self.adopted_hyp, self.nodes, self.transitions, self.obs_names)
            if lat is not None:
                fitted, _ = fit_latent_candidate_fast(self.adopted_hyp, self.nodes, self.transitions,
                                                      self.labels, self.initial_obs, self.env_id, precomputed_lat=lat)
                if fitted is not None:
                    model, statuses, reasons, lats = fitted
                    self.model = model; self.node_latents = lats
                    self.rule_statuses = dict(statuses); self.rule_reasons = dict(reasons)
                    self.gate = GatedModel(model, self.config, self.rule_statuses, None)
        elif self.visible_model is not None:
            self._refresh_visible_statuses()
            self.model = self.visible_model
            self.gate = GatedModel(self.model, self.config, self.rule_statuses, None)
        elif self.model is None:
            self._refit_dirty_actions(set(self.labels))
            if self.visible_model is not None:
                self._refresh_visible_statuses()
                self.model = self.visible_model
                self.gate = GatedModel(self.model, self.config, self.rule_statuses, None)
        # certificate/uncertainty gate
        if (self.flags.get("cert") or self.flags.get("uncertainty")) and self.model is not None:
            self._build_certified_gate()
        elif self.model is not None:
            base = self.gate if isinstance(self.gate, GatedModel) else GatedModel(self.model, self.config, self.rule_statuses, None)
            self.gate = base
        ver_wall = time.perf_counter() - ver_wall0; ver_cpu = time.process_time() - ver_cpu0
        wall = time.perf_counter() - t0; cpu = time.process_time() - c0
        self.verification_stage_actions = self.actions_used() - int(res.metrics.get("real_action_executions", 0))
        counters = self.adapter.counters.as_dict()
        # update result to reflect verification stage and phase22 metrics
        res.config = self.phase22_config
        res.model = self.model; res.gate = self.gate
        res.rule_status = dict(self.rule_statuses); res.rule_reasons = dict(self.rule_reasons)
        res.model_status = getattr(self.model, "status", "UNKNOWN")
        res.unresolved = list(getattr(self.model, "unresolved", []))
        res.counters = counters
        res.hypotheses = self.hypothesis_attempts
        res.contradiction_trace = self.contradiction_trace
        res.discovery_wall_seconds = wall; res.discovery_cpu_seconds = cpu
        m = res.metrics
        m.update({
            "phase22_config": self.phase22_config,
            "hypothesis_attempts": len(self.hypothesis_attempts),
            "incorrect_hypotheses_eliminated": sum(1 for a in self.hypothesis_attempts if a["outcome"] in
                ("inconsistent", "fit_failed", "eliminated_by_evidence", "eliminated_by_experiment", "eliminated_by_validation")),
            "environmental_attempts": self.total_sequence_runs + len(self.transitions),
            "real_action_executions": self.actions_used(),
            "targeted_experiments": self.targeted_experiments,
            "construction_attempts": self.construction_revisions,
            "candidate_model_constructions": self.candidate_model_constructions,
            "counterexamples": self.counterexamples,
            "need_state_recognized_action": self.need_state_action,
            "first_contradiction_action": self.first_contradiction_action,
            "first_validated_action": self.first_validated_action,
            "validated_latent_discovery": bool(self.validated_final and self.latent_adopted),
            "latent_state_discovered": bool(self.validated_final and self.latent_adopted),
            "discovered_latent_vars": list(self.adopted_hyp.var_names) if self.adopted_hyp else [],
            "discovered_hypothesis": self.adopted_hyp.name if self.adopted_hyp else None,
            "discovered_hypothesis_params": self.adopted_hyp.params if self.adopted_hyp else None,
            "rollbacks": self.rollbacks, "validation_failures": self.validation_failures,
            "failure_stage": self.failure_stage,
            "verification_rollbacks": self.verification_rollbacks,
            "verification_refits": self.verification_refits,
            "state_verify_actions": self.state_verify_actions,
            "state_verify_experiments": self.state_verify_exp,
            "state_verify_conflicts": self.state_verify_conflicts,
            "rule_verify_actions": self.rule_verify_actions,
            "rule_verify_experiments": self.rule_verify_exp,
            "rule_verify_failures": self.rule_verify_failures,
            "relationship_actions": self.relationship_actions,
            "relationship_experiments": self.relationship_exp,
            "relationship_failures": self.relationship_failures,
            "adaptive_bfs_calls": self.adaptive_bfs_calls,
            "adaptive_bfs_visited": self.adaptive_bfs_visited,
            "adaptive_max_depth_found": self.adaptive_max_depth_found,
            "invariant_checks": self.invariant_checks,
            "invariant_violations": self.invariant_violations,
            "invariant_actions": self.invariant_actions,
            "milestones": list(self.milestones),
            "certificate_hash": self.certificate.content_hash if self.certificate else None,
            "certificate_model_hash": self.certificate.model_hash if self.certificate else None,
            "certificate_valid": self.certificate.verify(self.model) if (self.certificate and not isinstance(self.model, UnknownModel)) else False,
            "uncertainty_reason": self._cert_reason if hasattr(self, "_cert_reason") else None,
            "stale_certificate_rejections": getattr(self.gate, "stale_rejections", 0),
            "scope_rejections": getattr(self.gate, "scope_rejections", 0),
            "uncertainty_rejections": getattr(self.gate, "uncertainty_rejections", 0),
            "verification_stage_actions": self.verification_stage_actions,
            "construction_wall_seconds": construction_wall,
            "construction_cpu_seconds": construction_cpu,
            "verification_wall_seconds": ver_wall,
            "verification_cpu_seconds": ver_cpu,
            "observations": int(counters.get("observations", 0)),
            "resets": int(counters.get("resets", 0)),
            "snapshots": int(counters.get("snapshots", 0)),
            "restores": int(counters.get("restores", 0)),
        })
        # Graph IR check
        if not isinstance(self.model, UnknownModel):
            try:
                spec = self.model.compile_graph_ir()
                m["graph_ir_compilable"] = bool(isinstance(spec, dict) and spec.get("variables"))
            except Exception:
                m["graph_ir_compilable"] = False
        else:
            m["graph_ir_compilable"] = False
        return res

    def _adaptive_verification_pass(self) -> bool:
        if not self.flags.get("adaptive") or self.model is None or self.adaptive_verification_done:
            return False
        if self.adaptive_verification_steps >= 3 or self.remaining() <= 0:
            self.adaptive_verification_done = True
            return False
        seqs = []
        if self.latent_adopted and len(self.candidate_pool) > 1:
            seq = self._adaptive_choose_sequence(self.candidate_pool, "E", min_len=2)
            if seq is not None:
                seqs.append(seq)
        if not seqs:
            cur = self.model
            vis = self.visible_model
            if isinstance(cur, LearnedWorldModel):
                if vis is None and self.action_rules:
                    vis = self._assemble_visible_model()
                if isinstance(vis, LearnedWorldModel) and vis is not cur:
                    seq = self._bfs_distinguishing(cur, vis, min(32, self.remaining()))
                    if seq is not None and len(seq) <= self.remaining():
                        seqs.append(seq)
        if not seqs:
            chosen = self._select_rule_verification_sequences(self.model, min(32, self.remaining()), count=1)
            if chosen:
                seqs.append(chosen[0])
        if not seqs:
            self.adaptive_verification_done = True
            return False
        seq = tuple(seqs[0])
        if len(seq) > self.remaining():
            self.adaptive_verification_done = True
            return False
        res = self._run_real_sequence_check(seq, "adaptive_deep_verification", model=self.model)
        self.adaptive_verification_steps += 1
        self.rule_verify_actions += res["executed"]
        self.rule_verify_exp += 1
        if res["mismatch"]:
            self._on_verification_mismatch("adaptive_deep_verification", res)
            self.adaptive_verification_done = False
            return True
        if self.latent_adopted:
            self._refit_candidates()
        if self.adaptive_verification_steps >= 1 and (not self.latent_adopted or len(self.candidate_pool) <= 1):
            self.adaptive_verification_done = True
        return True

    def _verification_stage(self) -> None:
        """Use reserved budget for verification after construction; bounded progress loop."""
        max_rounds = 40
        rounds = 0
        while self.remaining() > 0 and rounds < max_rounds:
            rounds += 1
            before_actions = self.actions_used()
            progressed = False
            if self.flags.get("state"):
                if self._state_verify_step():
                    progressed = True
            if (self.need_state_action is not None and not self.latent_adopted
                    and self.remaining() >= 8):
                did = self._run_latent_episode()
                if did:
                    self.rule_verified_this_adoption = False
                    self.relationship_done_for_version = -1
                    self.adaptive_verification_done = False
                    progressed = True
                    continue
            if self.model is not None:
                if self.flags.get("rule"):
                    if self._rule_verification_pass():
                        progressed = True
                        self.adaptive_verification_done = False
                        continue
                if self.flags.get("adaptive"):
                    if self._adaptive_verification_pass():
                        progressed = True
                        continue
                if self.flags.get("relationship"):
                    if self._relationship_verification_pass():
                        progressed = True
                        self.adaptive_verification_done = False
                        continue
                if self.flags.get("invariant"):
                    if self._invariant_verification_pass():
                        progressed = True
                        self.adaptive_verification_done = False
                        continue
            if not progressed or self.actions_used() == before_actions:
                break

    def _build_certified_gate(self):
        # Determine uncertainty / scope reason.
        reason = None
        uncertain_actions = []
        if self.flags.get("uncertainty"):
            if not self.latent_adopted:
                if self.need_state_action is not None:
                    reason = "unresolved_hidden_state_need_actions"
                    uncertain_actions = sorted(self.same_context_conflict_actions)
                    if not uncertain_actions:
                        uncertain_actions = sorted({c.get("action") for c in self.contradiction_trace if c.get("action")})
                    for t in self.transitions:
                        pass
                    if not uncertain_actions:
                        uncertain_actions = list(self.labels)
                elif self.failure_stage and "verification" in str(self.failure_stage):
                    reason = "verification_unresolved"
                elif not self._model_fits_all_evidence(self.model):
                    reason = "model_does_not_fit_evidence"
            else:
                if not self.validated_final:
                    reason = "latent_not_validated"
                elif not self._model_fits_all_evidence(self.model):
                    reason = "latent_model_inconsistent_with_evidence"
                else:
                    if len(self.candidate_pool) > 1 and self.flags.get("adaptive"):
                        sigs = set()
                        for c in self.candidate_pool:
                            sig = self._model_obs_signature(c.model, tuple(self.labels[:min(3, len(self.labels))] * 2))
                            if sig is not None:
                                sigs.add(sig)
                        if len(sigs) > 1:
                            reason = "competing_hypotheses_unresolved"
        scope = {
            "evidence_records": len(self.transitions),
            "actions_interface": list(self.labels),
            "validated_latent": bool(self.validated_final and self.latent_adopted),
            "hypothesis": self.adopted_hyp.name if self.adopted_hyp else None,
            "latent_vars": list(self.adopted_hyp.var_names) if self.adopted_hyp else [],
            "rule_status": dict(self.rule_statuses),
            "state_verify_actions": self.state_verify_actions,
            "rule_verify_experiments": self.rule_verify_exp,
            "relationship_experiments": self.relationship_exp,
            "adaptive_max_depth_found": self.adaptive_max_depth_found,
            "unresolved_assumptions": list(getattr(self.model, "unresolved", [])),
            "verifier_version": "phase22-cert-v1",
        }
        lic = self.flags.get("monitor") or self.flags.get("invariant")
        scope["uncertain_actions"] = list(uncertain_actions)
        cert_uncertainty = reason
        if uncertain_actions and reason == "unresolved_hidden_state_need_actions":
            cert_uncertainty = None  # action-level uncertainty gate, not blanket refusal
        cert = Certificate.build(self.model, scope, self.labels, uncertainty=cert_uncertainty,
                                 uncertain_actions=uncertain_actions)
        self.certificate = cert; self.uncertainty_reason = reason; self._cert_reason = reason
        base = self.gate if isinstance(self.gate, GatedModel) else GatedModel(self.model, self.config, self.rule_statuses, None)
        # Scope monitor for F: observed bounds over visible variables; abstains on unsupported extrapolation.
        # Invariant-directed falsification is used during verification. We do not
        # apply hard observed-range abstention to rollout predictions because it
        # rejects valid long-horizon extrapolation; scope is recorded in the cert.
        self.gate = CertifiedGate(base, self.model, cert, enforce_cert=True,
                                  invariant_bounds=None, scope_monitor=False)


def construct_phase22(config: str, env_id: str, world, budget: int, seed: int = 2026) -> Phase21Result:
    if config == "A":
        # frozen Phase21 best configuration E
        from phase21.engine import construct_phase21
        res = construct_phase21("E", env_id, world, budget, seed=seed)
        res.config = "A"
        try:
            res.metrics["phase22_config"] = "A"
        except Exception:
            pass
        return res
    # Config B uses frozen Phase21 candidate fitting + fixed stale-map only; C-F use bounded fast fit during verification-integrated runs.
    import phase21.engine as _eng
    old_fit = _eng.fit_latent_candidate
    if config != "B":
        _eng.fit_latent_candidate = fit_latent_candidate_fast
    try:
        return Phase22Constructor(world, config, env_id, budget, seed).run()
    finally:
        _eng.fit_latent_candidate = old_fit
