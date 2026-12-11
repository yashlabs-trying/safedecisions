# Causal Abstraction Results

## Profile (`reports/phase2/raw/abstraction_profile.json`)

Over the 65 planned SQLite/Git tasks:

| Domain | Max BFS states expanded | Mean expanded | Max generated | Max actions | Max variables |
|---|---:|---:|---:|---:|---:|
| SQLite | **34** | 9.6 | 1,343 | 6 | 7 |
| Git | **15** | 5.6 | 343 | 5 | 3 |

Compile time (1.87 ms SQLite, 0.36 ms Git) is larger than the entire search for most
tasks. Model size is already tiny (≤7 variables, ≤6 actions). There is no evidence
that irrelevant state is a search bottleneck.

## Experiment decision: DEFER (not implemented)

Conservative dependency slicing/CEGAR would add:

* a soundness obligation (omitted variables must not affect the verified property),
* a refinement loop and new failure modes,
* code and maintenance complexity,

with no measurable end-to-end benefit at the observed search sizes. A candidate plan
found in a slice would still need full-model/native verification, so it cannot reduce
the mandatory verification cost.

## What would justify revisiting

* Real tasks with thousands of entities and thousands of expanded states.
* A measured case where compile+search is a material fraction of total decision cost.
* A concrete omitted-variable counterexample showing current search wastes work.

Until then, the retained planner uses the full model. No abstraction code exists in
the active product.
