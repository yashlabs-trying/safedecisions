# Phase 5 Failure Atlas

## Product planner (42 tasks, 11 successes)

* 20 feasible tasks timed out at the 10 s cap.
* 2 feasible tasks hit the expansion budget; none exhausted the frontier.
* On the 9 infeasible tasks: 5 timed out, 3 exhausted the frontier, 1 hit the budget.
* No invalid plan was emitted; 0 unsafe executions.
* Primary cause: **search explosion over assignment permutations**, not incorrect
  native semantics. The 16-workload case already exceeds 8 s.

## CP-SAT

* 33/33 feasible solved; 9/9 infeasible proved.
* Failures begin at 500 workloads under a 10 s cap (`UNKNOWN`, not infeasible).
* No invalid plan; all plans replayed.

## Fast Downward

* 33/33 feasible solved; 9/9 infeasible unsolved.
* No invalid plan observed.
* Main overhead is per-process translator/driver (~3 s), not search.
* Not tested beyond 24 workloads.

## Snapshot BFS

* 0/33 feasible within 30 expanded nodes.
* 110,889 native transition attempts; 1,260 expanded nodes.
* Failure cause: budgeted uninformed search, not incorrect transitions.

## Dynamic replanning

* Product 1/8; CP-SAT 8/8; snapshot 0/8.
* Product failure is the same assignment search explosion.

## Competitor wins not hidden

* Fast Downward and CP-SAT both solve every feasible assignment task that the product
  fails.
* CP-SAT is the Pareto winner on this suite for correctness, latency, and infeasibility.
* The product wins nothing on this assignment suite except zero-token execution; even
  that is matched by CP-SAT/FD at $0.

## Not tested

Database, Git, real deployment, cross-system, and strong-model Mini-SWE failures are
outside this evidence.
