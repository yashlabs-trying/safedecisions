"""Phase 23 Engine A (discovery) + Engine B (continuous truth maintenance) prototype.

Built on frozen Phase21/22 code without editing them. Key additions:
- continuous verification scheduled during construction (no fixed 20% reserve)
- proactive root-contrast state sufficiency probes + conditional-affine effect synthesis
- competing hypothesis pool/adaptive deep search and optional scheduling/memory/ledger hooks
"""
from __future__ import annotations
import copy, hashlib, json, time
from collections import deque
from typing import Any, Dict, List, Optional, Sequence, Tuple

from phase17.model import LearnedWorldModel, UnknownModel
from phase20.mechanisms import GatedModel, GatePrediction
from phase21.engine import (
    IncrementalConstructor, Candidate, _hypothesis_consistent, _model_signature_sequence,
    _hypothesis_consistent as _hc,
)
from phase22.engine22 import Phase22Constructor, Certificate, CertifiedGate, contrast_sequences, structured_sequences
from phase22.fast_fit import fit_latent_candidate_fast

FAMILY_FOR_KIND = {
    "flag_gate_toggle_reset": "bool_toggle_reset", "flag_latch_set_reset": "bool_set_reset",
    "flag_guard_toggle": "bool_toggle", "flag_mirror_toggle": "bool_toggle",
    "counter_inc_reset_bonus": "counter_inc_reset", "counter_cap_bonus": "counter_inc_cap_reset",
    "counter_up_down": "counter_up_down_cap", "prev_repeat_boost": "prev_action_flag",
    "prev_strike_gate": "prev_action_flag", "prev_pair_effect": "prev_action_flag",
    "prev_sequence_gate": "prev_action_flag", "mode_router": "mode_cycle", "mode_gate": "mode_cycle",
    "mode_accumulate": "mode_cycle", "mode_four": "mode_cycle", "delay_signal": "delay_timer",
    "delay_value": "delay_timer", "delay_toggle": "delay_timer", "mod_gate": "mode_cycle",
    "mod_accum": "mode_cycle", "combo_flag_counter": "flag_counter",
    "combo_two_flags_and": "two_flags", "combo_two_flags_xor": "two_flags",
}


def _interleaved_contrast_sequences(labels: List[str], max_horizon: int = 6) -> List[Tuple[str, ...]]:
    """Interleave patterns across ordered pairs so monotonic-pair conflicts appear early."""
    labels = list(labels)
    out = []; seen = set()
    pairs = [(a, b) for a in labels for b in labels if a != b]
    patches = [
        lambda a, b: [a, a, a, a, b], lambda a, b: [a, a, a, b, b],
        lambda a, b: [a, a, b, b, b], lambda a, b: [a, b, b, b, b],
        lambda a, b: [a, a, b], lambda a, b: [a, b, b],
        lambda a, b: [a, b, a], lambda a, b: [a, a, a, b],
    ]
    for pat in patches:
        for a, b in pairs:
            s = tuple(pat(a, b))
            if len(s) <= max_horizon and s not in seen:
                seen.add(s); out.append(s)
    return out


class TruthLedger:
    """Independent evidence/knowledge ledger with dependency invalidation and versioned certs."""
    def __init__(self):
        self.entries: Dict[str, Dict[str, Any]] = {}
        self.invalidations: List[Dict[str, Any]] = []
        self.counterexamples: List[Dict[str, Any]] = []
        self.promotions: List[Dict[str, Any]] = []
        self.revocations: List[Dict[str, Any]] = []
        self.repairs: List[Dict[str, Any]] = []
        self.version = 0

    @staticmethod
    def rule_key(label): return f"rule:{label}"

    def promote(self, label: str, rule: Any, evidence_count: int, scope: Dict[str, Any], step: int):
        self.version += 1
        key = self.rule_key(label)
        prev = self.entries.get(key)
        rec = {
            "key": key, "label": label, "version": self.version, "parent_version": prev.get("version") if prev else None,
            "content_hash": hashlib.sha256(json.dumps({"pre": rule.precondition, "eff": rule.effects}, sort_keys=True, default=str).encode()).hexdigest()[:16],
            "evidence_count": evidence_count, "scope": dict(scope), "step": step,
            "status": "SUPPORTED_WITHIN_SCOPE", "dependencies": list(scope.get("dependencies", [])),
            "tested_horizon": scope.get("tested_horizon", 0), "assumptions": scope.get("assumptions", []),
        }
        self.entries[key] = rec
        self.promotions.append(rec)
        return rec

    def record_counterexample(self, label: str, detail: Dict[str, Any], step: int):
        self.counterexamples.append({"label": label, "step": step, "detail": detail, "version": self.version})

    def invalidate(self, label: str, reason: str, step: int, affected: Optional[List[str]] = None):
        key = self.rule_key(label)
        prev = self.entries.get(key)
        if prev:
            prev["status"] = "STALE"
        rec = {"key": key, "label": label, "reason": reason, "step": step,
               "affected": list(affected or [label]), "version": self.version}
        self.invalidations.append(rec); self.revocations.append(rec)
        return rec

    def record_repair(self, label: str, reason: str, step: int, success: bool, strategy: str):
        self.repairs.append({"label": label, "reason": reason, "step": step, "success": success,
                             "strategy": strategy, "version": self.version})

    def summary(self):
        return {"entries": len(self.entries), "promotions": len(self.promotions),
                "invalidations": len(self.invalidations), "revocations": len(self.revocations),
                "counterexamples": len(self.counterexamples), "repairs": len(self.repairs),
                "stale": sum(1 for e in self.entries.values() if e.get("status") == "STALE"),
                "current_version": self.version,
                "last_invalidations": self.invalidations[-20:],
                "last_repairs": self.repairs[-20:]}


class Phase23Constructor(Phase22Constructor):
    def __init__(self, world, config: str, env_id: str, budget: int, seed: int = 2026,
                 memory: Any = None, ledger: Optional[TruthLedger] = None):
        # initialize Phase22 fields with no layers/flags
        super().__init__(world, "B", env_id, budget, seed)
        self.phase23_config = config
        self.flags = {"state": False, "rule": False, "relationship": False,
                      "adaptive": False, "cert": False, "uncertainty": False,
                      "invariant": False, "monitor": False}
        # Phase23 mapping
        self.proactive = config in ("D", "E", "F", "G", "H", "I")
        self.competing = config in ("E", "F", "G", "H", "I")
        self.scheduler = config in ("F", "G", "H", "I")
        self.use_memory = config in ("G", "H", "I")
        self.use_ledger = config in ("H", "I")
        self.full_truth = config == "I"
        # C-I continuous verification uses rule + adaptive verification; state/relationship optional
        if config in ("C", "D", "E", "F", "G", "H", "I"):
            self.flags["rule"] = True
            self.flags["adaptive"] = True
            self.flags["state"] = config in ("C",)  # D+ uses proactive branch probes instead
            self.flags["relationship"] = config == "I"
            self.flags["invariant"] = config == "I"
        if config in ("G", "H", "I"):
            self.flags["cert"] = True
        if config in ("H", "I"):
            self.flags["uncertainty"] = True
        if config == "I":
            self.flags["monitor"] = True
        self.memory = memory
        self.ledger = ledger or (TruthLedger() if self.use_ledger else None)
        self.continuous_verification = config in ("C", "D", "E", "F", "G", "H", "I")
        self._cont_sig = None
        self.phase23_proactive_actions = 0
        self.phase23_verification_actions = 0
        self.phase23_verification_cycles = 0
        self.phase23_memory_hits = 0
        self.phase23_memory_transfers = 0
        self.phase23_competing_candidates = 0
        self._memory_candidate = None
        self._proactive_done = False
        self._last_verification_revision = None
        self._repair_attempts = 0
        self.phase23_deferred_batches = 0
        self._latent_retry_at = 0
        self._handled_contradiction_index = -1

    def _fit_pool_batch(self, consistent, max_models):
        # bigger competing candidate pool for E+
        k = max(max_models, 12 if (self.proactive or self.competing) else max_models)
        added = 0; at = self.actions_used()
        for hyp, _stale_lat, idx in consistent:
            if idx in self.eliminated_hyp_indices: continue
            lat, reason = _hypothesis_consistent(hyp, self.nodes, self.transitions, self.obs_names)
            if lat is None:
                self._attempt_log(hyp, idx, "inconsistent", reason or "inconsistent", at)
                self.eliminated_hyp_indices.add(idx); continue
            fitted, err = fit_latent_candidate_fast(hyp, self.nodes, self.transitions, self.labels,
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
            if added >= k: break
        self.phase23_competing_candidates = max(self.phase23_competing_candidates, len(self.candidate_pool))
        return added

    def _generate_hypotheses(self):
        if not self.latent_enabled:
            return
        if self.all_hypotheses is None:
            from phase21.hypotheses import generate_hypotheses
            base = generate_hypotheses(self.labels)
            if self.proactive:
                # Generic proactive family priority: repeated-action state probes most
                # strongly implicate counters/timers/modes; place these simple families first.
                prio = ["counter_inc_reset", "counter_inc_cap_reset", "counter_up_down_cap",
                        "mode_cycle", "delay_timer", "bool_toggle", "bool_toggle_reset",
                        "bool_set_reset", "prev_action_flag", "two_flags", "flag_counter"]
                ordered = []
                for fam in prio:
                    ordered.extend([h for h in base if h.family == fam])
                ordered.extend([h for h in base if h not in ordered])
                self.all_hypotheses = ordered
            else:
                groups = {}
                for h in base: groups.setdefault(h.family, []).append(h)
                order = sorted(groups, key=lambda f: (min(h.complexity for h in groups[f]), f))
                ordered = []
                maxn = max((len(v) for v in groups.values()), default=0)
                for i in range(maxn):
                    for f in order:
                        if i < len(groups[f]): ordered.append(groups[f][i])
                self.all_hypotheses = ordered
        return super()._generate_hypotheses()

    def _run_latent_episode(self) -> bool:
        if not self.latent_enabled:
            return False
        k = 16 if (self.proactive or self.competing) else 8
        if not self.hypotheses_evaluated:
            self._generate_hypotheses()
            if not self.candidate_pool:
                return True
        if not self.candidate_pool and self.deferred_consistent:
            self._fit_pool_batch(self.deferred_consistent, k)
            self.deferred_consistent = self.deferred_consistent[k:]
        if not self.candidate_pool:
            return False
        self._refit_candidates()
        if not self.candidate_pool:
            self.failure_stage = self.failure_stage or "candidate_pool_empty_after_refit"
            return True
        pool_sorted = sorted(self.candidate_pool, key=lambda c: (c.hyp.complexity, c.hyp_index))
        # Competing mode: try one adaptive distinguishing experiment first when available.
        if len(pool_sorted) > 1 and self.competing and getattr(self, "_phase23_pool_experiments", 0) < 2:
            seq = self._choose_sequence(pool_sorted, "E" if self.info_guided else "D")
            if seq is not None and len(seq) <= self.remaining():
                rows = self._execute_sequence(seq, "targeted_hypothesis_experiment")
                if rows:
                    self._phase23_pool_experiments = getattr(self, "_phase23_pool_experiments", 0) + 1
                    self._refit_candidates()
                    if not self.candidate_pool and self.deferred_consistent:
                        self._fit_pool_batch(self.deferred_consistent, k)
                        self.deferred_consistent = self.deferred_consistent[k:]
                    return True
        # Sequential hypothesis validation: try the simplest candidate on fresh real
        # sequences; if it fails, eliminate it and try the next competing candidate.
        cand = pool_sorted[0]
        seq = self._choose_sequence([cand], "E" if self.info_guided else "D", min_len=2)
        if seq is None:
            chosen = self._select_rule_verification_sequences(cand.model, min(32, max(0, self.remaining())), count=1)
            if chosen:
                seq = chosen[0]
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
        self.eliminated_hyp_indices.add(cand.hyp_index)
        self.candidate_pool = [c for c in self.candidate_pool if c.hyp_index != cand.hyp_index]
        self._refit_candidates()
        if not self.candidate_pool and self.deferred_consistent:
            self._fit_pool_batch(self.deferred_consistent, k)
            self.deferred_consistent = self.deferred_consistent[k:]
        self.failure_stage = "validation_failed"
        return True

    def _run_proactive_root_probes(self):
        if not self.proactive or self._proactive_done:
            return
        self._proactive_done = True
        cap = min(60, max(0, int(self.budget * 0.20)))
        if cap < 2: return
        seqs = _interleaved_contrast_sequences(self.labels, 6)
        used = 0
        for seq in seqs:
            if used >= cap or self.remaining() <= 0: break
            if self.need_state_action is not None: break
            if len(seq) > cap - used or len(seq) > self.remaining(): continue
            if tuple(seq) in self.observed_histories: continue
            rows = self._execute_sequence(seq, "proactive_state_sufficiency")
            used += len(rows)
            self.phase23_proactive_actions += len(rows)
            if self.need_state_action is not None:
                break

    def _run_continuous_verification(self) -> bool:
        if not self.continuous_verification or not self.latent_adopted or self.model is None:
            return False
        sig = (self.construction_revisions, self.adopted_hyp.name if self.adopted_hyp else None,
               len(self.candidate_pool), self.rollbacks)
        if sig == self._cont_sig:
            return False
        self._cont_sig = sig
        before = self.actions_used(); changed = False
        # reset per-version verification flags so one verification cycle per model revision
        self.rule_verified_this_adoption = False
        self.adaptive_verification_done = False
        self.relationship_done_for_version = -1
        if self.flags.get("rule"):
            if self._rule_verification_pass(): changed = True
        if self.flags.get("adaptive") and self.latent_adopted:
            if self._adaptive_verification_pass(): changed = True
        if self.flags.get("relationship") and self.latent_adopted:
            if self._relationship_verification_pass(): changed = True
        if self.flags.get("invariant") and self.latent_adopted:
            if self._invariant_verification_pass(): changed = True
        self.phase23_verification_cycles += 1
        self.phase23_verification_actions += max(0, self.actions_used() - before)
        # ledger updates
        if self.ledger is not None:
            for label, r in (self.rule_statuses or {}).items():
                if r == "SURVIVED":
                    rule = getattr(self.model, "actions", {}).get(label)
                    if rule is not None:
                        self.ledger.promote(label, rule, len(self.transitions),
                                            {"rule_status": self.rule_statuses, "latent": self.adopted_hyp.name if self.adopted_hyp else None,
                                             "tested_horizon": self.adaptive_max_depth_found,
                                             "dependencies": []}, self.actions_used())
                elif r in ("CONTRADICTED",):
                    self.ledger.invalidate(label, "verification contradiction", self.actions_used())
            for c in self.contradiction_trace[-3:]:
                self.ledger.record_counterexample(c.get("action"), c, c.get("action_index", self.actions_used()))
        self._last_verification_revision = self.construction_revisions
        return changed or self.actions_used() > before

    def _on_verification_mismatch(self, stage, res):
        # ledger audit before inherited repair behavior
        self._repair_attempts += 1
        self._handled_contradiction_index = self.actions_used()
        if self.ledger is not None:
            for t in res.get("rows", [])[:3]:
                self.ledger.record_counterexample(t.action, {"stage": stage, "accepted": t.accepted}, self.actions_used())
            labels = sorted({t.action for t in res.get("rows", [])})
            for l in labels:
                self.ledger.invalidate(l, stage, self.actions_used(), labels)
        super()._on_verification_mismatch(stage, res)
        if self.latent_adopted:
            # successful in-place refit increments construction_revisions; ledger repair log
            if self.ledger is not None:
                for l in sorted({t.action for t in res.get("rows", [])}):
                    self.ledger.record_repair(l, stage, self.actions_used(), bool(self.latent_adopted), "in_place_refit")
            self._cont_sig = None
        else:
            self._cont_sig = None

    # run loop: full-budget incremental construction + continuous verification / proactive state search
    def run(self):
        t0 = time.perf_counter(); c0 = time.process_time()
        any_ver = self.continuous_verification
        self.in_construction_phase = False  # allow Phase23 hooks but no Phase22 reserve
        error = None
        try:
            self._init()
            self._run_proactive_root_probes()
            initial_probe = min(self.budget, max(1, min(4, len(self.labels))))
            for _ in range(initial_probe):
                if self.remaining() <= 0: break
                t, _, _ = self._explore_one(); self._refit_dirty_actions({t.action})
            while self.remaining() > 0:
                if self.latent_enabled:
                    if self.latent_adopted and self.contradiction_trace:
                        last = self.contradiction_trace[-1]
                        if last["action_index"] > max(self.first_validated_action or -1, self._handled_contradiction_index) and last["action_index"] == self.actions_used():
                            self.rollbacks += 1
                            self.rule_verified_this_adoption = False
                            self.adaptive_verification_done = False
                            self._cont_sig = None
                            self._restore_visible_model()
                            self.candidate_pool = []
                            self.hypotheses_evaluated = False
                            self.hypothesis_search_exhausted = False
                            self.failure_stage = "adopted_latent_contradicted_rollback"
                            self._refit_dirty_actions(set(self.labels))
                    warmup = min(45, max(8, self.budget // 2))
                    need_latent = (self.need_state_action is not None and self.actions_used() >= warmup
                                   and self.need_state_action <= self.actions_used())
                    # For configs without proactive, optional state verification early-like C
                    if self.flags.get("state") and self.need_state_action is None and not self.latent_adopted and self.remaining() > 0:
                        if self._state_verify_step():
                            continue
                    if need_latent and not self.latent_adopted and self.remaining() > 0:
                        if self.actions_used() >= self._latent_retry_at:
                            before_h = self.actions_used()
                            did = self._run_latent_episode()
                            if did:
                                self._cont_sig = None
                                if self.actions_used() == before_h and not self.latent_adopted:
                                    self._latent_retry_at = self.actions_used() + 6
                                continue
                            self._latent_retry_at = self.actions_used() + 6
                if self.continuous_verification and self.latent_adopted:
                    if self._run_continuous_verification():
                        continue
                t, pred, conflict = self._explore_one()
                if not self.latent_adopted:
                    dirty = set(); actual = (bool(t.accepted), t.after_obs, t.reward, bool(t.terminated), t.invariants)
                    if pred is None:
                        if t.action not in self.action_rules and self.rule_statuses.get(t.action) != "CONTRADICTED":
                            dirty.add(t.action)
                    elif pred != actual:
                        if self.rule_statuses.get(t.action) != "CONTRADICTED" or conflict:
                            dirty.add(t.action)
                    if conflict: dirty.add(t.action)
                    if dirty: self._refit_dirty_actions(dirty)
            # final refit / gate
            if not self.latent_adopted:
                self._refit_dirty_actions(set(self.labels))
                if self.visible_model is not None:
                    self._refresh_visible_statuses(); self.model = self.visible_model
                    self.gate = GatedModel(self.model, self.config, self.rule_statuses, None)
            else:
                lat, _ = _hypothesis_consistent(self.adopted_hyp, self.nodes, self.transitions, self.obs_names)
                if lat is not None:
                    fitted, _ = fit_latent_candidate_fast(self.adopted_hyp, self.nodes, self.transitions,
                                                           self.labels, self.initial_obs, self.env_id, precomputed_lat=lat)
                    if fitted is not None:
                        model, statuses, reasons, lats = fitted
                        self.model = model; self.node_latents = lats
                        self.rule_statuses = dict(statuses); self.rule_reasons = dict(reasons)
                        self.gate = GatedModel(model, self.config, self.rule_statuses, None)
                else:
                    self.validated_final = False
            # certificate/uncertainty gate for G/H/I (cert flags)
            if (self.flags.get("cert") or self.flags.get("uncertainty")) and self.model is not None:
                self._build_certified_gate()
            elif self.model is not None:
                base = self.gate if isinstance(self.gate, GatedModel) else GatedModel(self.model, self.config, self.rule_statuses, None)
                self.gate = base
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        if self.model is None:
            self.model = UnknownModel(self.env_id, error or "no_partial_model", metadata={"labels": self.labels})
            self.gate = GatedModel(self.model, self.config, {l: "INSUFFICIENT" for l in self.labels}, "no_model")
            self.rule_statuses = {l: "INSUFFICIENT" for l in self.labels}
            self.rule_reasons = {l: "no_model" for l in self.labels}
        wall = time.perf_counter() - t0; cpu = time.process_time() - c0
        counters = self.adapter.counters.as_dict()
        # build result using inherited structures (Phase22 method logic replicated compactly)
        from phase21.engine import Phase21Result
        metrics = {
            "hypothesis_attempts": len(self.hypothesis_attempts),
            "incorrect_hypotheses_eliminated": sum(1 for a in self.hypothesis_attempts if a["outcome"] in
                ("inconsistent", "fit_failed", "eliminated_by_evidence", "eliminated_by_experiment", "eliminated_by_validation")),
            "environmental_attempts": self.total_sequence_runs + len(self.transitions),
            "targeted_experiments": self.targeted_experiments, "sequence_runs": self.total_sequence_runs,
            "construction_attempts": self.construction_revisions,
            "candidate_model_constructions": self.candidate_model_constructions,
            "real_action_executions": self.actions_used(),
            "observations": int(counters.get("observations", 0)), "resets": int(counters.get("resets", 0)),
            "snapshots": int(counters.get("snapshots", 0)), "restores": int(counters.get("restores", 0)),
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
            "rollbacks": self.rollbacks, "validation_failures": self.validation_failures,
            "failure_stage": self.failure_stage, "model_revisions": self.construction_revisions,
            "hypothesis_search_exhausted": self.hypothesis_search_exhausted,
            "graph_ir_compilable": False,
            "phase22_config": self.phase23_config, "phase23_config": self.phase23_config,
            "verification_rollbacks": self.verification_rollbacks,
            "verification_refits": self.verification_refits,
            "state_verify_actions": self.state_verify_actions, "state_verify_experiments": self.state_verify_exp,
            "state_verify_conflicts": self.state_verify_conflicts,
            "rule_verify_actions": self.rule_verify_actions, "rule_verify_experiments": self.rule_verify_exp,
            "rule_verify_failures": self.rule_verify_failures,
            "relationship_actions": self.relationship_actions, "relationship_experiments": self.relationship_exp,
            "relationship_failures": self.relationship_failures,
            "adaptive_bfs_calls": self.adaptive_bfs_calls, "adaptive_bfs_visited": self.adaptive_bfs_visited,
            "adaptive_max_depth_found": self.adaptive_max_depth_found,
            "invariant_checks": self.invariant_checks, "invariant_violations": self.invariant_violations,
            "invariant_actions": self.invariant_actions, "milestones": list(self.milestones),
            "certificate_hash": self.certificate.content_hash if self.certificate else None,
            "certificate_model_hash": self.certificate.model_hash if self.certificate else None,
            "certificate_valid": self.certificate.verify(self.model) if (self.certificate and not isinstance(self.model, UnknownModel)) else False,
            "uncertainty_reason": getattr(self, "_cert_reason", None),
            "stale_certificate_rejections": getattr(self.gate, "stale_rejections", 0),
            "scope_rejections": getattr(self.gate, "scope_rejections", 0),
            "uncertainty_rejections": getattr(self.gate, "uncertainty_rejections", 0),
            "verification_stage_actions": 0,
            "phase23_proactive_actions": self.phase23_proactive_actions,
            "phase23_verification_actions": self.phase23_verification_actions,
            "phase23_verification_cycles": self.phase23_verification_cycles,
            "phase23_competing_candidates": self.phase23_competing_candidates,
            "phase23_repair_attempts": self._repair_attempts,
            "construction_wall_seconds": wall, "construction_cpu_seconds": cpu,
            "verification_wall_seconds": 0.0, "verification_cpu_seconds": 0.0,
            "ledger": self.ledger.summary() if self.ledger is not None else None,
        }
        if not isinstance(self.model, UnknownModel):
            try:
                spec = self.model.compile_graph_ir(); metrics["graph_ir_compilable"] = bool(isinstance(spec, dict) and spec.get("variables"))
            except Exception: metrics["graph_ir_compilable"] = False
        return Phase21Result(
            config=self.phase23_config, env_id=self.env_id, budget=self.budget,
            model=self.model, gate=self.gate, rule_status=dict(self.rule_statuses),
            rule_reasons=dict(self.rule_reasons), model_status=getattr(self.model, "status", "UNKNOWN"),
            unresolved=list(getattr(self.model, "unresolved", [])),
            discovery_wall_seconds=wall, discovery_cpu_seconds=cpu, counters=counters,
            metrics=metrics, hypotheses=self.hypothesis_attempts,
            contradiction_trace=self.contradiction_trace, error=error,
        )


def construct_phase23(config: str, env_id: str, world, budget: int, seed: int = 2026,
                      memory: Any = None, ledger: Optional[TruthLedger] = None):
    if config == "A":
        from phase22.engine22 import construct_phase22
        res = construct_phase22("B", env_id, world, budget, seed=seed)
        res.config = "A"; res.metrics["phase23_config"] = "A"
        return res
    if config == "B":
        from phase22.engine22 import construct_phase22
        res = construct_phase22("D", env_id, world, budget, seed=seed)
        res.config = "B"; res.metrics["phase23_config"] = "B"
        return res
    import phase21.engine as _eng
    old_fit = _eng.fit_latent_candidate
    _eng.fit_latent_candidate = fit_latent_candidate_fast
    try:
        return Phase23Constructor(world, config, env_id, budget, seed, memory=memory, ledger=ledger).run()
    finally:
        _eng.fit_latent_candidate = old_fit
