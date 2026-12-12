# Phase 6 Root-Cause Profile

## Measured failure

The frozen Phase 5 product A* exhausted its 10 s budget on 20 of 33 feasible
assignment tasks. Across the 42-task run it expanded **1,059,094** states, generated
**23,710,202** successors, and retained **1,324,990** unique states. It solved only 11.

The task is a one-to-one compatibility assignment with dependency ordering. A* was
exploring equivalent workload-placement permutations instead of solving the assignment
structure.

## New native path

The specialized assignment solver expands **0** search states, generates **0**
successors, and reaches 33/33 feasible tasks plus 9/9 infeasibility classifications in
**0.715 s** total (470 actions). Old total wall was 296.6 s; median task latency fell
from ~10.0 s to ~0.013 s.

## Breaking point

Old product: 12 workloads solved in 0.57 s; 16 workloads timed out at 8 s.
New product: 250 workloads in 5.04 s; 500 workloads in 52.6 s (single run).
CP-SAT: 250 in 6.78 s; 500 returned UNKNOWN at 10 s.

## What was and was not measured

Measured: expanded/generated/unique states, wall time, plan validity, infeasibility
status, scaling sizes. Not separately instrumented: per-phase state-copying, hashing,
constraint-checking, heuristic, and priority-queue times. The state-count and runtime
evidence is sufficient to identify permutation search as the dominant cause; the
sub-component timings are **UNTESTED**.

## Conclusion

The loss was computational search complexity, not a simulation-fidelity defect. The
smallest justified fix was a native matching fast path, not a larger heuristic stack.
