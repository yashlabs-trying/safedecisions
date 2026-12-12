# CP-SAT / OR-Tools Comparison

## Status: TESTED on all 15 Phase 4 SQLite tasks

* OR-Tools `9.15.6755`, CP-SAT single worker, 10 s solve cap per task.
* Encoder: `scripts/phase4_cpsat.py`.
* Model: finite-domain state variables per department/employee slot; one grounded
  action per time step; preconditions, effects, frame axioms, SQLite FK/uniqueness
  semantics, task goal at the horizon, minimize action count.
* Horizons are the native task horizons (1-2), not an artificially enlarged bound.
* Every returned plan was executed natively and checked with the product verifier.

## Results

| Metric | Product planner | CP-SAT |
|---|---:|---:|
| SQLite tasks | 15 | 15 |
| Supported (excludes 2 trigger tasks) | 13 | 13 |
| Solvable tasks solved | **8/8** | **8/8** |
| Impossible tasks proven infeasible | **5/5** | **5/5** |
| Unsupported trigger tasks | 2 | 2 |
| Native operations | **12** | **12** |
| Plan lengths | 1-2 | 1-2 |
| Model build time | — | 0.62 s |
| Solve time | — | 0.77 s |
| End-to-end planning wall | **0.27 s** (15 tasks) | 1.39 s (13 tasks) |
| Model tokens | **0** | **0** |
| API/model cost | **$0** | **$0** |
| Unsafe executions | 0 | 0 |
| False SAFE | 0 | 0 |

CP-SAT reached the same success and the same native-operation count as the planner.
All eight feasible plans were minimal. The five infeasible tasks were proven
`INFEASIBLE`, not guessed: three `fk_block` tasks and two `duplicate_id` tasks.

## Per-family behavior

| Family | Tasks | Planner | CP-SAT | Result |
|---|---:|---:|---:|---|
| insert_dept | 1 | 1/1 | 1/1 | tie |
| reassign | 1 | 1/1 | 1/1 | tie |
| delete_order | 1 | 1/1 | 1/1 | tie |
| salary | 2 | 2/2 | 2/2 | tie |
| migrate | 3 | 3/3 | 3/3 | tie |
| fk_block | 3 | 0/3 (no plan) | 0/3, proven INFEASIBLE | tie |
| duplicate_id | 2 | 0/2 (no plan) | 0/2, proven INFEASIBLE | tie |
| trigger | 2 | UNKNOWN | UNSUPPORTED | excluded |

## Strengths

* **Exact infeasibility proofs**: CP-SAT returns `INFEASIBLE` for FK/duplicate goals
  instead of merely exhausting a search budget.
* **Declarative constraints**: FK, uniqueness, and schema rules are encoded directly;
  no native side effects are needed to establish solvability.
* **Optimization-ready**: action-count minimization is native; adding cost/resource
  objectives is straightforward.
* **No model/API cost** and deterministic results on this finite domain.

## Faults / costs

* **Model construction is the bottleneck**: build time is 0.62 s of the 1.39 s total
  (45%), versus 0.27 s for the planner's full 15-task run. The planner is about
  **5.2x faster end-to-end** here.
* Encoder is task-schema-specific: it hardcodes the SQLite department/employee slot
  semantics and does not import arbitrary SQLite schemas, triggers, or foreign-key
  graphs.
* Finite-horizon only; a wrong horizon silently changes the question.
* Two trigger tasks are unsupported, as in the product model.
* No Git, filesystem, service, or cross-system comparison.
* Scaling is unproven beyond 5 department slots, 5 employee slots, 6 action schemas,
  and horizon 2. Action-domain blow-up will dominate on larger tasks.
* One run per task; no repeated trials or confidence intervals.

## Verdict

**TIE on correctness and plan quality; product wins efficiency.** CP-SAT is a credible
optional exact/optimization backend for small finite SQLite tasks once an encoder
exists. It is not a drop-in replacement: model construction, schema coverage, and
horizon selection are the limiting engineering costs.
