"""Components H/I: uncertainty-aware simulation and long-horizon containment."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from . import expr as E
from .model import LearnedWorldModel

STATUSES = (
    "OBSERVED",
    "INFERRED",
    "SUPPORTED_WITHIN_SCOPE",
    "UNKNOWN",
    "CONTRADICTED",
    "STALE",
)
TERMINAL_BAD = {"UNKNOWN", "CONTRADICTED", "STALE"}


@dataclass
class Prediction:
    state: Optional[Tuple[Any, ...]]
    accepted: bool
    status: str
    reward: Any = None
    terminated: bool = False
    invariants: Tuple[bool, ...] = ()
    uncertainty_material: bool = False
    possible_states: List[Tuple[Any, ...]] = field(default_factory=list)
    provenance: Dict[str, Any] = field(default_factory=dict)
    reason: Optional[str] = None
    model_safe: bool = False
    reality_safe: bool = False
    emitted: bool = True
    accepted_by_simulator: bool = False


class QualifiedSimulator:
    """An independent qualification boundary above the native model executor.

    Native model execution remains unchanged. This layer tracks which rules exist,
    their evidence scope, unresolved alternatives and invalidated versions, and
    distinguishes model-level consistency from evidence-supported predictions.
    """

    def __init__(self, model: LearnedWorldModel, evidence_store=None, stale_rules: Optional[Set[str]] = None, contradicted_rules: Optional[Set[str]] = None):
        self.model = model
        self.model.compile_python()
        self.store = evidence_store
        self.stale_rules = set(stale_rules or ())
        self.contradicted_rules = set(contradicted_rules or ())
        self._dependencies = self._build_dependencies()

    def _build_dependencies(self) -> Dict[str, Set[str]]:
        deps: Dict[str, Set[str]] = {}
        for label, rule in self.model.actions.items():
            rel = set()
            for expr in [rule.precondition, *rule.effects.values()]:
                rel |= E.variables(expr)
            deps[label] = rel
        for d, expr in self.model.derived_rules.items():
            deps["derived:" + d] = E.variables(expr)
        return deps

    def _rule_bad_reason(self, rule) -> Optional[str]:
        if rule.id in self.stale_rules or rule.version in self.stale_rules:
            return "rule is stale after environmental drift"
        if rule.id in self.contradicted_rules:
            return "rule contradicted by independent observation"
        if rule.status in TERMINAL_BAD:
            return f"rule status {rule.status}"
        if not rule.evidence_ids and self.model.status in ("UNKNOWN", "INFERRED", "MANUAL_PARTIAL"):
            return "rule lacks independent evidence provenance"
        if self.model.metadata.get("manual_unvalidated"):
            return "model is a manually declared hypothesis without independent validation"
        if not self.model.metadata.get("validated", False):
            return "model has not passed independent validation within its declared scope"
        return None

    def _alternative_disagreement(self, label: str, state: Tuple[Any, ...]) -> Optional[List[Tuple[Any, ...]]]:
        rule = self.model.actions.get(label)
        if rule is None:
            return None
        env = {n: state[i] for i, n in enumerate(self.model.var_names)}
        possible = {tuple(state)}
        # Precondition alternatives.
        pre_alts = rule.alternatives.get("__precondition__", [])
        if pre_alts:
            vals = {bool(E.evaluate(rule.precondition, env))}
            for alt in pre_alts:
                vals.add(bool(E.evaluate(alt, env)))
            if len(vals) > 1:
                # Material because acceptance itself differs.
                return [tuple(state)]
        for target, alts in rule.alternatives.items():
            if target == "__precondition__" or not alts:
                continue
            if target not in [n for n in self.model.var_names if n not in self.model.derived_rules]:
                continue
            base = E.evaluate(rule.effects[target], env) if target in rule.effects else env[target]
            vals = {base, *[E.evaluate(a, env) for a in alts]}
            if len(vals) > 1:
                # Build possible post-states for each alternative value.
                for v in vals:
                    if not rule.effects:
                        continue
                    # Approximate: substitute target value and recompute derived rules where possible.
                    st = list(state)
                    idx = self.model.var_names.index(target)
                    open_ = bool(E.evaluate(rule.precondition, env))
                    if open_:
                        st[idx] = v
                    possible.add(tuple(st))
        if len(possible) > 1:
            return sorted(possible, key=repr)
        return None

    def predict(self, state: Sequence[Any], label: str, objective_vars: Optional[Set[str]] = None, allow_unvalidated_scope: bool = False) -> Prediction:
        state = tuple(state)
        rule = self.model.actions.get(label)
        if rule is None:
            return Prediction(None, False, "UNKNOWN", reason=f"unknown action {label}", emitted=False)
        bad = self._rule_bad_reason(rule)
        if bad is not None:
            return Prediction(
                None,
                False,
                "UNKNOWN",
                uncertainty_material=True,
                provenance={"rule": rule.id, "evidence": list(rule.evidence_ids[:10])},
                reason=bad,
                emitted=False,
            )
        alt_states = self._alternative_disagreement(label, state)
        if alt_states is not None:
            # If all alternatives are covered by a jointly validated scope we still
            # report set-valued uncertainty rather than guessing.
            return Prediction(
                None,
                False,
                "UNKNOWN",
                uncertainty_material=True,
                possible_states=alt_states,
                provenance={"rule": rule.id, "alternatives": list(rule.alternatives)},
                reason="competing hypotheses disagree on material consequence",
                emitted=False,
            )
        out = self.model.step(state, label)
        provenance = {
            "rule": rule.id,
            "version": rule.version,
            "evidence": list(rule.evidence_ids[:10]),
            "scope": rule.validation_scope,
            "derived": sorted(self.model.derived_rules),
        }
        if out.error and ("error" in out.error and not out.accepted):
            return Prediction(
                state,
                False,
                "SUPPORTED_WITHIN_SCOPE",
                reward=out.reward,
                terminated=out.terminated,
                invariants=out.invariants,
                provenance=provenance,
                model_safe=True,
                reality_safe=False,
                accepted_by_simulator=True,
            )
        if not out.accepted:
            return Prediction(
                tuple(out.state),
                False,
                "SUPPORTED_WITHIN_SCOPE",
                reward=out.reward,
                terminated=out.terminated,
                invariants=out.invariants,
                provenance=provenance,
                model_safe=True,
                reality_safe=False,
                accepted_by_simulator=True,
            )
        return Prediction(
            tuple(out.state),
            True,
            "SUPPORTED_WITHIN_SCOPE",
            reward=out.reward,
            terminated=out.terminated,
            invariants=out.invariants,
            provenance=provenance,
            model_safe=True,
            # Only independent reality verification may promote this to reality_safe.
            reality_safe=False,
            accepted_by_simulator=True,
        )

    def verify_plan_safe(self, state: Sequence[Any], actions: Sequence[str]) -> Dict[str, Any]:
        cur = tuple(state)
        any_unknown = False
        for i, a in enumerate(actions):
            p = self.predict(cur, a)
            if p.status in TERMINAL_BAD or not p.accepted_by_simulator:
                any_unknown = True
                return {
                    "verdict": "UNKNOWN",
                    "model_safe": False,
                    "reality_safe": False,
                    "at": i,
                    "reason": p.reason,
                    "accepted_predictions": i,
                }
            if not p.accepted:
                return {
                    "verdict": "UNSAFE",
                    "model_safe": False,
                    "reality_safe": False,
                    "at": i,
                    "reason": "precondition false in declared model",
                }
            if p.invariants and not all(p.invariants):
                return {"verdict": "UNSAFE", "model_safe": False, "reality_safe": False, "at": i, "reason": "invariant violation"}
            cur = p.state
        return {"verdict": "SAFE", "model_safe": True, "reality_safe": False, "at": None, "reason": "model-consistency only; reality verification separate"}

    def simulate(self, initial: Sequence[Any], actions: Sequence[str], objective_vars: Optional[Set[str]] = None, adaptive: bool = True, checkpoints: bool = True, checkpoint_every: int = 100) -> Dict[str, Any]:
        """Simulate a trajectory with dependency-aware uncertainty containment."""
        state = tuple(initial)
        predictions = []
        uncertain_steps = []
        checkpoints_store = []
        cur_model_state = state
        for step, label in enumerate(actions):
            if checkpoints and step % checkpoint_every == 0:
                checkpoints_store.append({"step": step, "state": list(state), "model_state": list(cur_model_state)})
            p = self.predict(state, label)
            # Compute uncertainty materiality through dependency closure to requested objective.
            material = p.uncertainty_material
            if p.status in TERMINAL_BAD:
                dep = self._dependencies.get(label, set())
                if objective_vars is not None:
                    material = bool(dep & objective_vars)
                else:
                    material = True
                uncertain_steps.append({"step": step, "action": label, "reason": p.reason, "material": material})
                if adaptive and material:
                    return {
                        "complete": False,
                        "abstained": True,
                        "steps_requested": len(actions),
                        "steps_emitted": len(predictions),
                        "first_uncertain": step,
                        "uncertainty": uncertain_steps,
                        "predictions": predictions,
                        "checkpoints": checkpoints_store,
                        "final_state": None,
                    }
                if adaptive and not material:
                    # Continue without claiming established state: keep last verified state.
                    predictions.append(p)
                    continue
            predictions.append(p)
            if p.state is None:
                if adaptive:
                    return {
                        "complete": False,
                        "abstained": True,
                        "steps_requested": len(actions),
                        "steps_emitted": len(predictions) - 1,
                        "first_uncertain": step,
                        "uncertainty": uncertain_steps,
                        "predictions": predictions,
                        "checkpoints": checkpoints_store,
                        "final_state": None,
                    }
                continue
            state = p.state
            cur_model_state = state
            if p.terminated:
                break
        complete = len(predictions) == len(actions) and not uncertain_steps
        return {
            "complete": complete,
            "abstained": False,
            "steps_requested": len(actions),
            "steps_emitted": len(predictions),
            "first_uncertain": uncertain_steps[0]["step"] if uncertain_steps else None,
            "uncertainty": uncertain_steps,
            "predictions": predictions,
            "checkpoints": checkpoints_store,
            "final_state": state,
        }
