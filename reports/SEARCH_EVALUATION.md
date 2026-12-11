# Search Evaluation

## Implemented algorithms (`src/search.rs`)

| Algorithm | Guarantee | Budget | Dedup |
|---|---|---|---|
| BFS | shortest **unweighted** plan; complete if frontier exhausted | expansions | exact visited |
| UCS | optimal cost (non-negative costs); complete | expansions | best-g per state |
| A* | optimal **iff** supplied heuristic is admissible and consistent; not verified by the engine | expansions | best-g per state |
| Beam | approximate; may prune the optimal plan | width × horizon | exact visited |
| MCTS (UCT) | anytime, no optimality claim; weak on sparse goals | rollouts | tree, not global |

All planners:
* only use grounded actions from the finite domains (no invented parameters),
* evaluate preconditions/permissions and never expand invalid actions,
* optionally prune successors that violate an invariant (`avoid_unsafe`, default on),
* return structured termination reasons (`goal`, `goal_initial`,
  `frontier_exhausted`, `horizon`, `budget`),
* are deterministic for a fixed seed,
* report `expanded`, `generated`, `unique_states`, `unsafe_successors`, `step_errors`,
  and `complete`.

`A*` uses the domain `heuristic` expression if present, otherwise `h=0` (i.e. it
degenerates to UCS). The engine does **not** prove admissibility; the CLI output
labels the algorithm but does not claim optimality for A*.

## Result contract (`PlanResult`)

Action ids and labels, per-step rewards, total reward, depth, final state, search
statistics, completeness, termination reason, and elapsed time. When a plan is
found, the CLI additionally runs `verify::check_plan` and attaches the verdict.

## Examples

`examples/inference_scaling.json`:

```
$ plan --goal 'utilization <= 0.5' --algo bfs --horizon 6
found=true depth=1 plan=["scale(api,3)"] generated=4 unique_states=3
plan_verification=SAFE
```

A plan that violates utilization:

```
$ checkplan --actions 'scale(api,1);set_load(api,9.0)'
UNSAFE, counterexample:
  scale(api,1)      (safe)
  set_load(api,9.0) invariant[1]  (utilization <= 0.9)
```

`checkplan` replay is independent of the planner (it re-simulates the returned
plan with the incremental executor and checks invariants).

## Generated-task results (100 tasks)

From `reports/raw_task_results.json` (BFS, horizon from the task, budget 20,000):

```
tasks=100  planned=88  verified_safe=88  false_safe=0  unknown=0
no_plan_complete=12   no_plan_incomplete=0   mean_plan_length=1.40
expanded sum=241 (max 25), generated sum=1,897, unique_states sum=589 (max 73)
```

Per domain:

| Domain | Tasks | Planned |
|---|---:|---:|
| inference | 20 | 18 |
| distributed systems | 20 | 20 |
| software engineering | 20 | 20 |
| database/permissions | 20 | 10 |
| long horizon | 20 | 20 |

The 12 no-plan cases were **exhaustively completed** (frontier exhausted within the
horizon), and the permissions domain intentionally includes goals that contradict the
policy bound (`need > limit`), demonstrating "no safe solution" detection. Every
planned task was independently replayed with the **reference** executor and the goal
re-checked; all 88 reached the goal and verified `SAFE`.

## What these results do and do not show

* They show the planner/executor/verifier chain is coherent on 100 small structured
  tasks and never produced a false SAFE.
* They do **not** constitute a search-performance benchmark. The tasks are shallow
  (mean plan length 1.4, max expanded 25) and easy for BFS. No node-per-second
  scaling curve, MCTS-vs-BFS quality comparison, or parallel scaling experiment was
  run.
* MCTS on sparse goals is weak by construction (random rollouts rarely hit an exact
  goal). In tests it runs correctly and returns verified plans when it finds one, but
  it is not recommended over BFS/UCS for these deterministic tasks.

## Limitations and risks

* Beam and MCTS can miss the optimal/only plan; results are not sound completeness
  claims. `complete` is only meaningful for exhaustive BFS/UCS.
* A* admissibility is a user obligation.
* No transposition sharing across planners or across worker threads.
* No progressive widening; the action space must be finitely grounded (capped at
  4,096 by default).
* Search memory is bounded only by the expansion budget, not by bytes.
