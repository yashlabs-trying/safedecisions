"""Phase 24 generalized mathematical world discovery prototype.

Configurations (all built on Phase 23 D incremental construction + continuous
verification without a fixed percentage reserve):
A Phase 23 D baseline (delegated to frozen code)
B + predictive history/state hypothesis families
C + generalized mathematical synthesis fitter (conditional-affine + primitives)
D + intelligent information-gain experiment selection
E = B + C + D
F = E + structured hypothesis evolution/mutation
G = F + explicit compositional discovery
H = G + persistent mathematical mechanism memory (cross-process store)
I = H + full truth/transfer protection (certificate/ledger/uncertainty/challenge)

All additions are research code under phase24; no benchmark labels/ids enter
hypothesis generation or fitting.
"""
from __future__ import annotations
import copy, time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from phase17 import expr as E
from phase17.model import UnknownModel, LearnedWorldModel
from phase20.mechanisms import GatedModel
from phase21.engine import IncrementalConstructor, Candidate, _hypothesis_consistent, _types_for, _env
from phase23.engine23 import Phase23Constructor, TruthLedger
import phase23.engine23 as _mod23
import phase21.engine as _mod21
from phase22.fast_fit import fit_latent_candidate_fast
from phase24.hypotheses24 import (generate_hypotheses24, composed_hypotheses, mutate_hypothesis,
                                  compose_hypotheses, simple_components)
from phase24.synthesis24 import fit_latent_candidate24
from phase24.experiments24 import select_sequence24, score_policy_summary
from phase24.memory import PersistentMechanismMemory


class Phase24Constructor(Phase23Constructor):
    def __init__(self, world, cfg: str, env_id: str, budget: int, seed: int = 2026,
                 memory: Optional[PersistentMechanismMemory] = None, ledger=None):
        # Base behavior is Phase23 D; then configure Phase24 components.
        super().__init__(world, "D", env_id, budget, seed, memory=memory, ledger=ledger)
        self.phase24_config = cfg
        # phase24 component switches
        self.use_psr = cfg in ("B", "E", "F", "G", "H", "I")
        self.use_synthesis = cfg in ("C", "E", "F", "G", "H", "I")
        self.use_experiments = cfg in ("D", "E", "F", "G", "H", "I")
        self.use_evolution = cfg in ("F", "G", "H", "I")
        self.use_composition = cfg in ("G", "H", "I")
        self.use_memory = cfg in ("H", "I") and memory is not None
        self.use_transfer_protection = cfg == "I"
        # retain Phase23 H/I verification/safety layers for H/I (no extra layers for B-G)
        if cfg in ("H", "I"):
            self.flags["cert"] = True
            self.flags["uncertainty"] = True
            self.use_ledger = True
            if self.ledger is None:
                self.ledger = TruthLedger()
        self.info_guided = self.use_experiments
        self.memory = memory if self.use_memory else None
        self.phase24_memory = memory if self.use_memory else None
        self.phase24_experiment_log: List[Dict[str, Any]] = []
        self.phase24_mutations: List[Dict[str, Any]] = []
        self.phase24_mutation_attempts = 0
        self.phase24_mutation_success = 0
        self.phase24_composed_added = 0
        self.phase24_composed_adopted = 0
        self.phase24_memory_retrievals: List[Dict[str, Any]] = []
        self.phase24_memory_pattern_map: Dict[str, Dict[str, Any]] = {}
        self.phase24_memory_family_priors: Dict[str, Any] = {}
        self.phase24_memory_applied = 0
        self.phase24_memory_challenges = 0
        self.phase24_hypotheses_generated = 0
        self._phase24_tried_mutations: set = set()
        self.phase24_experiment_actions = 0

    # ------------------------------------------------------------------ helpers
    def _schema24(self) -> Dict[str, Any]:
        obs = tuple(self.initial_obs)
        names = [f"v{i}" for i in range(len(obs))]
        types = _types_for(obs, [], len(obs)) or {n: "int" for n in names}
        return {"n_obs": len(obs), "n_actions": len(self.labels),
                "obs_types": [types.get(f"v{i}") for i in range(len(obs))]}

    def _memory_retrieve(self) -> List[Dict[str, Any]]:
        if not self.use_memory or self.memory is None:
            return []
        try:
            schema = self._schema24()
            retrieved = self.memory.retrieve(schema, limit=32)
            self.phase24_memory_retrievals = retrieved
            for p in retrieved:
                self.memory.challenge(p["id"], self.env_id)
                self.phase24_memory_challenges += 1
            self.phase24_memory_family_priors = {}
            for p in retrieved:
                self.phase24_memory_family_priors.setdefault(p["family"], []).append(p)
            return retrieved
        except Exception:
            return []

    def _memory_match_hyp(self, hyp) -> Optional[Dict[str, Any]]:
        if not self.use_memory or not self.phase24_memory_retrievals:
            return None
        for p in self.phase24_memory_retrievals:
            if p["family"] != hyp.family:
                continue
            np = p.get("numeric_params", {})
            matched = True
            for k, v in np.items():
                if k in hyp.params and hyp.params[k] != v:
                    matched = False; break
            if matched:
                return p
        # family-only match (adaptation candidate)
        for p in self.phase24_memory_retrievals:
            if p["family"] == hyp.family:
                return p
        return None

    # ------------------------------------------------------- hypothesis search
    def _fit_pool_batch(self, consistent, max_models):
        """Family-diverse candidate pool fitting (Phase24)."""
        added = 0; at = self.actions_used(); k = max(max_models, 18)
        fam_count = {}
        for hyp, _stale_lat, idx in consistent:
            if idx in self.eliminated_hyp_indices:
                continue
            if added >= k:
                break
            # at most 3 variants per family per batch to preserve competing structures
            if fam_count.get(hyp.family, 0) >= 3:
                continue
            c = self._fit_candidate_hyp(hyp, idx, at)
            if c is None:
                continue
            self.candidate_pool.append(c)
            added += 1
            fam_count[hyp.family] = fam_count.get(hyp.family, 0) + 1
            self.phase23_competing_candidates = max(self.phase23_competing_candidates, len(self.candidate_pool))
        return added

    def _generate_hypotheses(self):
        if not self.latent_enabled:
            return
        if self.all_hypotheses is None:
            memo = self._memory_retrieve()
            hs = generate_hypotheses24(self.labels, include_psr=self.use_psr,
                                       include_extra=self.use_psr)
            if self.use_composition:
                try:
                    comps = composed_hypotheses(self.labels, limit=48)
                except Exception:
                    comps = []
                # insert composition candidates after simple single-var families so
                # they are reached when individual explanations fail
                hs = hs + comps
                self.phase24_composed_added = len(comps)
            # priority ordering: proactive families first (Phase23), memory priors next,
            # then complexity/family diversity.
            prio = ["counter_inc_two_resets", "counter_inc_reset", "counter_inc_cap_reset", "counter_cap_only",
                    "counter_inc_only", "counter_up_down_cap", "mode_cycle", "timer_cycle",
                    "delay_timer", "bool_toggle", "bool_toggle_reset", "bool_set_reset",
                    "prev_action_flag", "two_flags", "flag_counter",
                    "psr_action_counts", "psr_action_ages", "psr_last_action",
                    "psr_last_action_single", "composed"]
            def base_rank(fam):
                return prio.index(fam) if fam in prio else len(prio) + 2
            def key(item):
                i, h = item
                mem = self._memory_match_hyp(h) if self.use_memory else None
                mem_rank = 0 if mem is not None else 1
                exact = 0
                if mem is not None:
                    np = mem.get("numeric_params", {})
                    exact = 0 if all(h.params.get(k) == v for k, v in np.items()) else 1
                # avoid huge PSR families monopolizing before simple latent rules
                if h.family == "psr_action_counts": base = base_rank("counter_inc_reset") + 4
                elif h.family == "psr_action_ages": base = base_rank("counter_inc_reset") + 5
                else: base = base_rank(h.family)
                return (mem_rank, exact, base, h.complexity, i)
            ordered = [h for _, h in sorted(enumerate(hs), key=key)]
            self.all_hypotheses = ordered
            self.phase24_hypotheses_generated = len(ordered)
            if self.use_memory:
                # associate generated hypothesis names with memory patterns for challenge evidence
                self.phase24_memory_pattern_map = {}
                for h in ordered:
                    p = self._memory_match_hyp(h)
                    if p is not None:
                        self.phase24_memory_pattern_map[h.name] = p
        return super()._generate_hypotheses()

    def _fit_candidate_hyp(self, hyp, idx: int, at: int):
        lat, reason = _hypothesis_consistent(hyp, self.nodes, self.transitions, self.obs_names)
        if lat is None:
            self._attempt_log(hyp, idx, "inconsistent", reason or "inconsistent", at)
            self.eliminated_hyp_indices.add(idx)
            return None
        fit_fn = fit_latent_candidate24 if self.use_synthesis else fit_latent_candidate_fast
        try:
            fitted, err = fit_fn(hyp, self.nodes, self.transitions, self.labels,
                                 self.initial_obs, self.env_id, precomputed_lat=lat)
        except Exception as exc:
            fitted, err = None, f"fit_exception:{type(exc).__name__}:{exc}"
        if fitted is None:
            self._attempt_log(hyp, idx, "fit_failed", err or "fit_failed", at)
            return None
        model, statuses, reasons, lats = fitted
        self.candidate_model_constructions += 1
        att_idx = self._attempt_log(hyp, idx, "consistent_candidate", "fits_all_observed_evidence", at)
        self.attempts_by_hyp_index[idx] = att_idx
        cand = Candidate(hyp, model, statuses, reasons, lats, att_idx, at, idx)
        if self.first_consistent_hypothesis_action is None:
            self.first_consistent_hypothesis_action = at
        return cand

    def _evolve_from_candidate(self, cand: Candidate, reason: str):
        if not self.use_evolution:
            return
        if self.phase24_mutation_attempts >= 36:
            return
        try:
            muts = mutate_hypothesis(cand.hyp, self.labels, max_variants=6)
        except Exception:
            muts = []
        at = self.actions_used()
        for mh in muts:
            if self.phase24_mutation_attempts >= 36:
                break
            sig = (cand.hyp.family, mh.name, self.actions_used() // 8)
            if sig in self._phase24_tried_mutations:
                continue
            self._phase24_tried_mutations.add(sig)
            self.phase24_mutation_attempts += 1
            if self.all_hypotheses is None:
                self.all_hypotheses = []
            idx = len(self.all_hypotheses) + 100000 + self.phase24_mutation_attempts
            mh.params = dict(mh.params); mh.params["parent"] = cand.hyp.name
            self.all_hypotheses.append(mh)
            c = self._fit_candidate_hyp(mh, idx, at)
            rec = {"at": at, "parent": cand.hyp.name, "mutation": mh.family,
                   "description": mh.description, "fit": bool(c), "reason": reason}
            if c is not None:
                self.candidate_pool.append(c)
                self.phase24_mutation_success += 1
                rec["accepted_to_pool"] = True
            self.phase24_mutations.append(rec)

    def _add_compositions(self, at: int, limit: int = 24):
        if not self.use_composition or self.phase24_composed_added > 120:
            return
        try:
            comps = composed_hypotheses(self.labels, limit=limit)
        except Exception:
            return
        if self.all_hypotheses is None:
            self.all_hypotheses = []
        added = 0
        for h in comps:
            if h.name in {x.name for x in self.all_hypotheses}:
                continue
            idx = len(self.all_hypotheses) + 200000 + len(self.phase24_mutations)
            self.all_hypotheses.append(h)
            self.phase24_composed_added += 1
            c = self._fit_candidate_hyp(h, idx, at)
            if c is not None:
                self.candidate_pool.append(c)
                added += 1
                if added >= 12:
                    break

    # -------------------------------------------------------- experiment choice
    def _adaptive_choose_sequence(self, candidates, mode, min_len: int = 1):
        if self.use_experiments:
            try:
                seq = select_sequence24(self, candidates, mode="adaptive_info" if self.use_transfer_protection else "info_gain",
                                        min_len=min_len, max_len=min(16, max(1, self.remaining())))
                if seq is not None and len(seq) <= self.remaining():
                    self.phase24_experiment_actions += len(seq)
                    return seq
            except Exception:
                pass
        return super()._adaptive_choose_sequence(candidates, mode, min_len=min_len)

    def _choose_sequence(self, candidates, mode, min_len: int = 1):
        if self.use_experiments and candidates:
            try:
                seq = select_sequence24(self, candidates, mode="adaptive_info" if self.use_transfer_protection else "info_gain",
                                        min_len=min_len, max_len=min(24, max(1, self.remaining())))
                if seq is not None and len(seq) <= self.remaining():
                    self.phase24_experiment_actions += len(seq)
                    return seq
            except Exception:
                pass
        return super()._choose_sequence(candidates, mode, min_len=min_len)

    # -------------------------------------------------------------- validation
    def _validate_candidate(self, cand: Candidate, seq):
        ok, detail = super()._validate_candidate(cand, seq)
        if ok and self.use_experiments:
            # Intelligent active falsification: try additional fresh boundary/horizon
            # sequences where candidate differs from the visible-only model or exercise
            # repeated actions that expose hidden state.
            try:
                from phase24.experiments24 import _dynamic_sequences
                from phase21.engine import _model_signature_sequence
                budget = min(30, max(0, self.remaining()))
                if budget >= 4:
                    cand_seqs = _dynamic_sequences(self, max_len=min(12, budget), limit=260)
                    vis = self.visible_model
                    if vis is None and self.action_rules:
                        try: vis = self._assemble_visible_model()
                        except Exception: vis = None
                    picks = []
                    used = 0
                    for sq in sorted(cand_seqs, key=lambda x: (-len(x), x)):
                        if len(sq) < 3 or len(sq) > budget - used:
                            continue
                        if tuple(sq) in self.executed_sequences or tuple(sq) in self.observed_histories:
                            continue
                        cs = _model_signature_sequence(cand.model, tuple(cand.model.initial), sq, self.n_obs)
                        vs = _model_signature_sequence(vis, tuple(vis.initial), sq, self.n_obs) if vis is not None else None
                        if vis is None or cs != vs or len(sq) >= 8:
                            picks.append(tuple(sq)); used += len(sq)
                        if len(picks) >= 2:
                            break
                    for sq in picks:
                        if len(sq) > self.remaining():
                            break
                        rows = self._execute_sequence(sq, "validation_candidate_phase24")
                        if not rows:
                            break
                        actual = tuple((bool(t.accepted), t.after_obs, t.reward,
                                        bool(t.terminated), t.invariants) for t in rows)
                        pred = _model_signature_sequence(cand.model, tuple(cand.model.initial), sq, self.n_obs)
                        if actual != pred:
                            ok = False
                            detail = "candidate_mismatch_on_phase24_active_falsification"
                            break
            except Exception:
                pass
        pat = self.phase24_memory_pattern_map.get(cand.hyp.name) if self.use_memory else None
        if ok:
            if pat is not None:
                self.phase24_memory_applied += 1
                try:
                    self.memory.record_accept(pat["id"], self.env_id,
                                              adapted_params=cand.hyp.params, reason="fresh_sequence_validation")
                except Exception:
                    pass
        else:
            if self.use_evolution:
                self._evolve_from_candidate(cand, detail)
            if self.use_composition and self.phase24_mutation_attempts % 4 == 0:
                self._add_compositions(self.actions_used())
            if pat is not None:
                try:
                    self.memory.record_reject(pat["id"], self.env_id, reason=f"validation_failed:{detail}")
                    if self.use_transfer_protection and hasattr(self.memory, "revoke"):
                        self.memory.revoke(pat["id"], self.env_id, reason="immediate_revocation_under_transfer_protection")
                except Exception:
                    pass
        return ok, detail

    def _adopt_candidate(self, cand: Candidate):
        ok = super()._adopt_candidate(cand)
        if ok:
            if cand.hyp.family == "composed" or cand.hyp.description.startswith("mutated"):
                self.phase24_composed_adopted += 1
            if self.use_memory and self.memory is not None:
                try:
                    schema = self._schema24()
                    known_ids = {x["id"] for x in self.phase24_memory_retrievals}
                    p = self.memory.write_pattern(cand.hyp.family, cand.hyp.params, schema,
                                                  self.env_id, var_types=cand.hyp.var_types,
                                                  complexity=cand.hyp.complexity,
                                                  initial=cand.hyp.initial, source="validated_discovery")
                    if p["id"] not in known_ids:
                        # newly discovered reusable mechanism gets one validation acceptance;
                        # promotion to Memory A requires a second independent environment
                        self.memory.record_accept(p["id"], self.env_id,
                                                  adapted_params=cand.hyp.params,
                                                  reason="validated_discovery")
                except Exception:
                    pass
        return ok

    # ---------------------------------------------------------------------- run
    def run(self):
        res = super().run()
        res.config = self.phase24_config
        res.metrics["phase24_config"] = self.phase24_config
        res.metrics.update({
            "phase24_use_psr": self.use_psr,
            "phase24_use_synthesis": self.use_synthesis,
            "phase24_use_experiments": self.use_experiments,
            "phase24_use_evolution": self.use_evolution,
            "phase24_use_composition": self.use_composition,
            "phase24_use_memory": bool(self.use_memory),
            "phase24_use_transfer_protection": self.use_transfer_protection,
            "phase24_hypotheses_generated": self.phase24_hypotheses_generated,
            "phase24_candidate_pool_max": self.phase23_competing_candidates,
            "phase24_mutation_attempts": self.phase24_mutation_attempts,
            "phase24_mutation_fits": self.phase24_mutation_success,
            "phase24_mutation_log": self.phase24_mutations[-20:],
            "phase24_composed_added": self.phase24_composed_added,
            "phase24_composed_adopted": self.phase24_composed_adopted,
            "phase24_experiment_summary": score_policy_summary(self.phase24_experiment_log),
            "phase24_experiment_log_tail": self.phase24_experiment_log[-10:],
            "phase24_experiment_actions": self.phase24_experiment_actions,
            "phase24_memory_retrievals": len(self.phase24_memory_retrievals),
            "phase24_memory_challenges": self.phase24_memory_challenges,
            "phase24_memory_pattern_applied": self.phase24_memory_applied,
            "phase24_memory_summary": self.memory.summary() if self.use_memory and self.memory is not None else None,
        })
        res.metrics["verification_stage_actions"] = int(self.phase23_verification_actions or 0)
        # record separate Phase24 flags in metadata of rules
        if isinstance(self.model, LearnedWorldModel):
            try:
                self.model.metadata["phase24_config"] = self.phase24_config
            except Exception:
                pass
        return res


def construct_phase24(config: str, env_id: str, world, budget: int, seed: int = 2026,
                      memory: Optional[PersistentMechanismMemory] = None, ledger=None):
    if config == "A":
        from phase23.engine23 import construct_phase23
        res = construct_phase23("D", env_id, world, budget, seed=seed)
        res.config = "A"
        res.metrics["phase24_config"] = "A"
        res.metrics["phase23_config"] = "D"
        return res
    ctor = Phase24Constructor(world, config, env_id, budget, seed, memory=memory, ledger=ledger)
    old21 = _mod21.fit_latent_candidate
    old23 = _mod23.fit_latent_candidate_fast
    try:
        fitfn = fit_latent_candidate24 if ctor.use_synthesis else fit_latent_candidate_fast
        _mod21.fit_latent_candidate = fitfn
        _mod23.fit_latent_candidate_fast = fitfn
        return ctor.run()
    finally:
        _mod21.fit_latent_candidate = old21
        _mod23.fit_latent_candidate_fast = old23
