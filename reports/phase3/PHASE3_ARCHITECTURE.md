# Phase 3 Architecture

Branch: `phase3/counterfactual-intelligence` from `c6fc9e9`.
Core Rust engine unchanged.

## Implemented in Phase 3

1. **Shared model adapter repair**
   * JSON-object response format, empty-content retry, token/cost accounting.
   * Fixes the reasoning-only/empty-content defect from the Phase 2 run.
2. **Frozen 30-task sealed suite** built from unused executable SQLite/Git
   configurations (15 each), with a manifest frozen before model runs.
3. **Deterministic native search condition** using the existing Rust BFS planner +
   native execution and independent goal checks.
4. **Counterfactual comparison** using the existing engine `compare` operation on a
   sealed sample (valid alternatives, unsafe-now/reachable, best reward).
5. **Root-cause analysis** and a matched fixed-adapter DeepSeek baseline on the 20
   development tasks.

## Not implemented / not run

* LLM-generated goal translation for hybrid planning.
* Advisor condition for DeepSeek.
* Adaptive fidelity router as an evaluated condition.
* Native classical search baseline (Condition G) with snapshot/rollback.
* Full 30-task model evaluation: only a 10-task sealed subset was run because API
  latency (~28 min per 10 tasks) exceeded the run budget.

## Design (target, partially realized)

```
Understand (LLM, optional)
    ↓
Translate goal (LLM, not run)
    ↓
Explore candidates (engine: BFS/UCS/A*/beam; compare)
    ↓
Verify constraints (engine; SAFE/UNSAFE/UNKNOWN)
    ↓
Select (policy / model)
    ↓
Guarded native execution
    ↓
Observe + discrepancy
```

The native search path is fully deterministic and requires zero model tokens. The
counterfactual layer is currently an engine API (`compare`) rather than an integrated
agent policy.

## Preserved Phase 1/2 mechanisms

State fingerprints, drift classification, receipts, guarded execution, and Rust
search/verification remain available and unchanged. None is on the Rust hot path.
