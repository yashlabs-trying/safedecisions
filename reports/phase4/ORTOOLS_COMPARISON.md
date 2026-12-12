# OR-Tools Comparison

## Status: smoke only / UNTESTED on tasks

* Cloned `google/or-tools` at `098e831`, LICENSE.
* Installed official `ortools 9.15.6755` in WSL user site.
* CP-SAT smoke test (`scripts/ortools_smoke.py`) returned
  **OPTIMAL x=3, y=1, objective=7**.

No bounded-horizon CP-SAT encoding of the 30 engineering tasks was built, so no task
comparison or latency claim is made.

## What would be required

* Time-indexed action variables and state constraints for each task.
* Resource/cost objective, feasibility model, dependency ordering.
* Building the model is part of measured latency.
* Distinguish bounded-horizon infeasibility from global infeasibility.
* Compare single-thread and multi-thread settings.

## Expected strengths (not measured here)

CP-SAT is strong for resource allocation, scheduling, and optimal constrained planning;
it is a natural backend for cost-minimization tasks. The bottleneck is model
construction and encoding executable side effects.

## Decision

**UNTESTED.** Keep OR-Tools as a candidate optional backend for resource/scheduling
tasks; do not integrate before an encoder and fair comparison.
