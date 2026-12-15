# Phase 17 Architecture

```
Unfamiliar environment
  -> Generic interaction interface (phase17/interaction.py)
  -> Environment discovery / evidence store (phase17/evidence.py, discovery.py)
  -> Adapter hypothesis retrieval and adversarial falsification (adapters.py)
  -> Deterministic compact rule synthesis (learner.py, model.py)
  -> Bounded competing hypothesis manager (hypotheses.py)
  -> Targeted experimentation / counterexample probing (exploration.py, discovery.py)
  -> Evidence-backed executable rules -> Graph IR compilation (model.py, existing Rust core)
  -> Uncertainty-aware simulation (uncertainty.py)
  -> Independent reality verification / drift correction (drift.py)
  -> Qualified RL experience admission (rl.py)
  -> Transferable mechanism library (transfer.py)
```

## Design rules actually implemented

- **Access separated from knowledge:** `GenericEnvironment` exposes `initial`, `observe`,
  `available_actions`, `try_step`, `reward`, `terminated`, `invariants`, plus optional
  snapshot/restore capabilities. No transition rules are encoded in the adapter.
- **Count all interaction cost:** `InteractionAdapter.counters` records inspections,
  observations, resets, snapshots, restores, actions and metadata queries.
- **Executable representation:** rules are typed AST tuples (`phase17/expr.py`), rendered
  to the existing Graph IR expression grammar and compiled by the unchanged Rust
  `Program::compile`. No arbitrary Python execution, no `eval` of generated text.
- **Derived state:** deterministic synthesis detects compact derived rules and compiles
  them as Graph IR `kind=derived` rules with topological dependency ordering.
- **Hypotheses bounded:** `HypothesisManager` caps candidates per target (default 12,
  global 96) with canonical dedup, contradiction pruning, support tracking and
  disagree/agree predictions. Model rules retain a small complexity-bounded alternative
  set; disagreement triggers UNKNOWN or targeted probes.
- **Uncertainty boundary:** `QualifiedSimulator` separates model-level consistency from
  reality; requires validated scope/evidence, rejects stale/contradicted/unvalidated
  rules, reports set-valued ambiguity, tracks checkpoints and adaptive abstention.
- **Evidence provenance:** immutable `EvidenceRecord`s with environment, version,
  initial state, action, before/after, acceptance, reward, termination, invariants,
  sequence, source, rule versions and dependencies; rule records reference evidence ids.
- **Versioned correction:** `repair_actions` re-synthesizes only affected action rules
  using post-drift evidence, bumps versions, preserves unaffected rule ids; rollback
  restores previous model versions / simulation checkpoints.
- **RL qualification:** class 1 observed, class 2 qualified simulated within scope,
  class 3 uncertain/stale/contradicted; quarantine, duplicate detection, independent
  reward/terminal verification, dependency-based invalidation.
- **Transfer:** individual `Mechanism` records carry rule, applicability, required
  observations, dependencies, evidence, validation scope, version, invalidation
  conditions; transfer must pass counterexample audit before provisional acceptance.

## Native core

The Rust core (`src/`) was not modified. `examples/phase17_driver.rs` is a thin
qualification interface over `Program`, `ReferenceExecutor`, `IncrementalExecutor` and
`search::plan`; it adds no transition semantics.

## Runtime/resource posture

Python standard library only in Phase 17; CPU-first; no GPU, network or paid inference;
bounded hypotheses; bounded candidate generation; bounded synthesis depth/candidates;
bounded adapter probe budgets; evidence store retention can be capped by callers (not
yet a persistent database).
