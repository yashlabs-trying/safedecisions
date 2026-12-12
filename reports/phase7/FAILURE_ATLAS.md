# Phase 7 Failure Atlas

## Missing Gate A capabilities

* Git cross-system tasks: not implemented.
* Full 10-30-table SQLite environment: not implemented; reused two-table Phase 4 DB.
* HTTP/port/service deployment: not implemented; child-process model only.
* Interrupted operations, rollback, concurrent modification: not implemented.
* 50 fresh tasks: 30 new + 20 historical; not fresh.
* 1,000 real transition fidelity tests: not run.
* Strong-model Mini-SWE: blocked by missing credential.
* Goal translation: not implemented.
* Real-state snapshot ablation: not implemented.
* Dynamic real-environment recovery: not implemented.

## Executed failures

* SQLite: 5 tasks are genuinely infeasible; no false success.
* No invalid plans in the 50-task manifest.
* No unsafe final state observed.

## Dominant remaining risks

1. Real environment semantics are shallow: child processes/files/DB rows, not a
   production application.
2. Cross-system test omits Git, so the hardest interaction is untested.
3. Competitor comparisons on real tasks are absent.
4. CPU/RSS profiling is incomplete.
5. The system remains assignment-specialized; weighted/capacity classes are unsupported.

## Competitor wins

On the assignment class, CP-SAT remains faster at small/blind scale. No real-environment
competitor comparison exists, so no winner is inferred there.
