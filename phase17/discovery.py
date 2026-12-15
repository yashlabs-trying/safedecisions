"""Unified discovery pipeline: interaction -> evidence -> rules -> hypotheses -> validation."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .evidence import EvidenceRecord, EvidenceStore
from .exploration import Explorer
from .interaction import InteractionAdapter
from .model import LearnedWorldModel, UnknownModel, synthesize_world_model


@dataclass
class DiscoveryResult:
    model: LearnedWorldModel
    store: EvidenceStore
    explorer: Explorer
    metrics: Dict[str, Any] = field(default_factory=dict)


def discover_environment(
    adapter: InteractionAdapter,
    env_id: str,
    seed: int = 1,
    action_budget: int = 260,
    max_states: int = 160,
    exploration_strategy: str = "hybrid",
    max_rounds: int = 6,
    validation_trajectories: int = 2,
    validation_steps: int = 60,
    refine: bool = True,
) -> DiscoveryResult:
    """Construct a world model with deterministic active probes + CEGIS refinement."""
    t0 = time.perf_counter()
    counters_start = adapter.counters.as_dict()
    store = EvidenceStore(env_id)
    explorer = Explorer(adapter, store, seed=seed)
    explorer.initialize()
    init_actions = adapter.counters.actions
    # Reserve a validation/counterexample budget; exploration alone can never prove
    # absence of a contradiction.
    explore_budget = max(0, int(action_budget * 0.5))
    explorer.explore(max_actions=explore_budget, max_states=max_states, strategy=exploration_strategy)
    exploration_actions = adapter.counters.actions - init_actions
    labels = list(explorer.labels)
    initial = explorer.initial_obs
    model: Optional[LearnedWorldModel] = None
    rounds = []
    mismatches_total = 0
    refinement_actions = 0
    validated_ok = False
    rng_counter = 0
    while True:
        try:
            model = synthesize_world_model(env_id, initial, labels, store.records, max_depth=4)
        except Exception as exc:
            model = UnknownModel(
                env_id,
                f"unsupported_or_inconsistent: {type(exc).__name__}: {exc}",
                metadata={"labels": labels, "initial_state": list(initial), "evidence_count": len(store.records)},
            )
            break
        round_info = {
            "round": len(rounds),
            "evidence": len(store.records),
            "unresolved": list(model.unresolved),
            "derived": sorted(model.derived_rules),
        }
        validation_rounds = sum(1 for r in rounds if r.get("validation_actions", 0) > 0)
        if not refine or validation_rounds >= max_rounds or len(rounds) >= max_rounds * 5:
            rounds.append(round_info)
            break
        remaining = action_budget - (adapter.counters.actions - init_actions)
        # Keep a small validation budget so refinement cannot loop forever.
        if remaining <= 0:
            rounds.append(round_info)
            break
        # Resolve competing retained hypotheses with targeted disagreement probes.
        if remaining > 2:
            before_probes = adapter.counters.actions
            nprobes = _probe_alternatives(explorer, model, max_probes=min(140, remaining // 2))
            used_probes = adapter.counters.actions - before_probes
            if used_probes > 0:
                refinement_actions += used_probes
                round_info.update({"disagreement_probes": used_probes})
                rounds.append(round_info)
                continue
        seeds = [seed * 1009 + 17 + rng_counter * 97 + j for j in range(validation_trajectories)]
        rng_counter += 1
        before_actions = adapter.counters.actions
        val = explorer.random_trajectory_refinement(
            model,
            max_steps=min(validation_steps, max(1, remaining // max(1, validation_trajectories))),
            seeds=seeds,
            stop_on_first=True,
        )
        used = adapter.counters.actions - before_actions
        refinement_actions += used
        mismatch_count = len(val["mismatches"])
        mismatches_total += mismatch_count
        if used > 0 and mismatch_count == 0:
            validated_ok = True
        round_info.update(
            {
                "validation_actions": used,
                "validation_mismatches": mismatch_count,
                "validated_ok": validated_ok,
                "first_mismatch": val["mismatches"][0] if val["mismatches"] else None,
            }
        )
        rounds.append(round_info)
        if mismatch_count == 0:
            break
        # Continue only if the counterexample added new evidence and budget remains.
        if used == 0 or adapter.counters.actions - init_actions >= action_budget:
            if adapter.counters.actions - init_actions < action_budget:
                # Give the model one more chance with the newly added counterexample.
                if len(rounds) < max_rounds:
                    continue
            break
    assert model is not None
    if isinstance(model, UnknownModel):
        validated_ok = False
    model.metadata.update(
        {
            "validated": validated_ok,
            "discovery": {
                "strategy": exploration_strategy,
                "seed": seed,
                "rounds": rounds,
                "initial_state": list(initial),
                "labels": labels,
                "derived_detected": sorted(model.derived_rules),
                "state_variables": model.metadata.get("state_variables"),
                "rule_families": model.metadata.get("rule_families"),
                "validated": validated_ok,
            }
        }
    )
    counters_end = adapter.counters.as_dict()
    metrics = {
        "env_id": env_id,
        "seed": seed,
        "strategy": exploration_strategy,
        "action_budget": action_budget,
        "exploration_actions": exploration_actions,
        "refinement_actions": refinement_actions,
        "total_actions": adapter.counters.actions - counters_start["actions"],
        "total_interactions": adapter.counters.total() - counters_start["total"],
        "states_seen": len(explorer.seen),
        "evidence_records": len(store.records),
        "rounds": len(rounds),
        "validation_mismatches": mismatches_total,
        "model_status": model.status,
        "unresolved": list(model.unresolved),
        "derived": sorted(model.derived_rules),
        "rule_count": len(model.actions) + len(model.derived_rules),
        "rule_bytes": len(str(model.to_rule_json())),
        "wall_seconds": time.perf_counter() - t0,
        "counters_start": counters_start,
        "counters_end": counters_end,
    }
    return DiscoveryResult(model=model, store=store, explorer=explorer, metrics=metrics)


def _probe_alternatives(explorer, model, max_probes: int = 32) -> int:
    """Execute probes where retained competing hypotheses disagree (active learning)."""
    from . import expr as E
    if isinstance(model, UnknownModel):
        return 0
    probes = 0
    var_names = list(model.var_names)
    states = list(explorer.snapshots.keys())
    for label, rule in sorted(model.actions.items()):
        if probes >= max_probes:
            break
        pre_c = [rule.precondition] + list(rule.alternatives.get("__precondition__", []))
        if len(pre_c) > 1:
            per_action = 0
            for st in states:
                if probes >= max_probes or per_action >= 4:
                    break
                if (st, label) in explorer.tried:
                    continue
                env = {var_names[i]: st[i] for i in range(len(var_names))}
                vals = set()
                for c in pre_c:
                    try:
                        vals.add(bool(E.evaluate(c, env)))
                    except Exception:
                        pass
                if len(vals) > 1:
                    explorer.step_from(st, label, source="hypothesis_disagreement")
                    probes += 1; per_action += 1
        for target, alts in rule.alternatives.items():
            if target == "__precondition__" or not alts or probes >= max_probes:
                continue
            base_expr = rule.effects.get(target)
            if base_expr is None:
                continue
            eff_c = [base_expr] + list(alts)
            per_action = 0
            for st in states:
                if probes >= max_probes or per_action >= 3:
                    break
                if (st, label) in explorer.tried:
                    continue
                env = {var_names[i]: st[i] for i in range(len(var_names))}
                vals = set()
                for c in eff_c:
                    try:
                        vals.add(repr(E.evaluate(c, env)))
                    except Exception:
                        pass
                if len(vals) > 1:
                    explorer.step_from(st, label, source="hypothesis_disagreement")
                    probes += 1; per_action += 1
    return probes
