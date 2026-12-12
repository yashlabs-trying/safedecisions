# Phase 7 Baseline Reproduction

Branch from `phase6/algorithmic-optimization` at `4e80890`.

The Phase 6 assignment results were preserved. Before Phase 7 changes, the exact 42-task
suite was 11/33 feasible for the old product, 33/33 for the Phase 6 matching product,
0 invalid plans, 296.6 s vs 0.715 s. Fast Downward 33/33 at 125.0 s; CP-SAT 33/33 at
0.574 s. Dynamic 1/8 vs 8/8.

Phase 7 added actual filesystem, process deployment and cross-system tasks; it did not
modify the frozen assignment tasks or labels. The old/new comparison remains available
in `reports/phase6/raw`.
