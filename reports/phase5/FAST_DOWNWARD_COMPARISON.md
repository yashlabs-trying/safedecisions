# Phase 5 Fast Downward Comparison

## Configuration

* Pinned Fast Downward `00e3620`, release build.
* PDDL encoder: `scripts/phase5_pddl.py`.
* Search: `lama-first` (satisficing heuristic), one task per driver invocation.
* 20 s process timeout; measured wall includes translator and driver startup.

## Results (42 tasks)

| Metric | Product A* | Fast Downward |
|---|---:|---:|
| Feasible tasks | 11/33 | **33/33** |
| Infeasible tasks unsolved | 9/9 | 9/9 |
| Native operations | 100 | 470 |
| Wall time | 296.6 s | 125.0 s |
| Timeouts | 20 feasible, 5 infeasible | 0 |
| Invalid plans | 0 | 0 |

Fast Downward solved every feasible assignment task and never produced an invalid
plan, including the 16-24 workload cases where the product timed out. Its overhead is
dominated by a ~3 s per-task driver/translator startup; search itself is milliseconds.

## Strengths

* Handles the combinatorial assignment structure at 24 workloads.
* Consistent plan validity across all 42 tasks.
* PDDL encoder is small for this shared representation.
* No false plan on infeasible tasks.

## Faults / costs

* Not a general six-environment encoder: no real SQLite trigger/model, Git merge, or
  cross-system semantics.
* Driver/startup overhead makes it 3 s/task even for trivial instances.
* `lama-first` is satisficing, not optimal; no cost-optimal run in this pass.
* PDDL grounding/action representation was adequate here but unproven at 500-10,000
  actions.
* Infeasible tasks were solved by exhausting the finite grounded model; global
  infeasibility beyond that horizon is not proven.

## Verdict

Fast Downward is **strictly better than the product planner on this assignment suite**
(33/33 vs 11/33 feasible, and lower total wall time despite per-task startup). This is
a genuine competitor win and a product breaking point.
