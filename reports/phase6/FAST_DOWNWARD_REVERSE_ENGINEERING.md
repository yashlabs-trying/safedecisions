# Fast Downward Reverse Engineering

## Version and configuration

* Pinned Fast Downward `00e3620`, release build.
* Tested configuration: `lama-first` via the upstream driver.
* PDDL: assignment predicates, grounded actions for allowed pairs, dependency
  preconditions, conjunction of all assigned goals.

## Measured behavior

* 33/33 feasible solved; 9/9 infeasible unsolved.
* 470 actions, 0 invalid plans.
* 125.0 s total; median ~2.97 s/task; startup/translation dominates small instances.

## Mechanisms consistent with the result

LAMA-first combines FF/landmark heuristics, preferred operators, and greedy search. The
measured advantage over old A* is that its heuristic avoids enumerating arbitrary
placement orders. The exact contribution of FF versus landmarks versus preferred
operators was **not ablated** in this pass; no claim about their individual percentages
is made.

## Adopted

No Fast Downward code was copied. The decisive mechanism for this benchmark was the
recognition that the product needed structural decomposition/matching, not a full
heuristic planning framework.

## Faults

* Not tested beyond 24 workloads.
* No cost-optimal configuration.
* Driver/translator overhead makes it slower than both the new native matcher and
  CP-SAT on this class.
* No SQLite/Git/cross-system semantics.
