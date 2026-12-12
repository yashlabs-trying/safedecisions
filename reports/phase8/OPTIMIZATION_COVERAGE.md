# Dispatch and independent checks

Native matching requires unit capacities, constant cost, pair compatibility and
slot-independent prerequisites. Augmenting paths are complete for matching,
with O(VE) worst-case time and O(V+E) storage. A deficient graph proves no full
matching for this schema. The acyclic dependency order costs O(V+E) including
selected edge lookup. The fallback is bounded search. A budget exit proves nothing.

`python3 scripts/phase8_contract.py` runs 150 small independent enumerations and
five calls per instance. See `raw/allocation.jsonl`. All 109 optima and 41 infeasible
results agreed. No solver is a mandatory Rust dependency.

| Optional route | Optimal | Infeasible | Median call ms |
|---|---:|---:|---:|
| OR-Tools square linear assignment | 50 | 1 | 0.111 |
| OR-Tools minimum-cost flow | 36 | 7 | 0.143 |
| OR-Tools CP-SAT | 23 | 26 | 1.925 |
| Empty compatibility row | 0 | 7 | — |

`scripts/phase8_allocate.py` accepts a matrix of nonnegative integer costs with
null forbidden edges, capacities and optional precedence. Each job goes to one
slot. Unit demand with scalar integer capacities is integral flow. Vector demands
are indivisible and require CP-SAT. Only OPTIMAL with a checked witness or
solver-proven infeasibility is conclusive. Other solver results return UNKNOWN.
A precedence cycle is impossible for strict ordering. Precedence does not alter
resource use over time. No duration or preemption semantics. Limits are 512 per
axis, eight resources, values up to one million, two seconds and one worker for
CP-SAT. Graph solvers have no internal wall guard. Use trusted bounded inputs.
These results qualify an external Python adapter only.
