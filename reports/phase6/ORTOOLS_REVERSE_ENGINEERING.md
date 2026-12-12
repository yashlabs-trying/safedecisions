# OR-Tools Reverse Engineering

## Version and measurement

* Pinned OR-Tools `9.15.6755` (Phase 5 checkout).
* Direct Boolean assignment model: one variable per allowed workload-slot pair; exactly
  one slot per workload; at most one workload per slot.
* Model construction was below timer resolution (<0.001 s); total solve time **0.574 s**
  for 42 tasks; 33/33 feasible and 9/9 infeasible.

## Mechanisms responsible for observed behavior

The measured behavior is consistent with:

* propagation of the `sum == 1` / `sum <= 1` constraints, which immediately remove
  incompatible choices;
* a compact assignment formulation that never enumerates permutations;
* conflict-driven infeasibility on empty domains and matching deficiencies;
* branch-and-bound/solver search only when propagation leaves choices.

## What was not established

No source-level ablation of individual CP-SAT mechanisms was run. We did **not** disable
presolve, symmetry handling, or specific propagators, and we did not measure their
individual contribution. Claims about which internal mechanism contributes most are
therefore **UNTESTED**.

## Adopted

Only the algorithmic lesson was adopted: classify the finite assignment structure and
solve it as matching/constraint satisfaction instead of permutation A*. No OR-Tools
source code was copied and OR-Tools is not a production dependency.

## Limitation

The Phase 5 representation is simpler than a general CP-SAT model: no multi-resource
capacity, costs, or sequential state transitions. CP-SAT remains superior for richer
constraint models that the native matcher cannot preserve.
