# Failure Atlas

## Planner failures (Phase 4 suite, 9/30)

* 7 proven no-plan tasks.
* 2 UNKNOWN tasks (unsupported trigger semantics).
* No solvable task failed (21/21 solvable solved).
* No unsafe execution; no false SAFE.

## Snapshot failures (15/30 + 2 unsupported)

* SQLite: 7 failures, matching the planner’s no-plan/unknown set; SQLite success equal
  (8/8 solvable).
* Git: 10 failures on multi-step commit/isolation/conflict tasks despite exhaustive
  search. The clone/worktree adapter failed to reproduce solvable plans; this is an
  **adapter defect**, not evidence against real snapshot search. Git snapshot results
  are excluded from superiority claims.
* `fk_block` verifier bug (missing FK-column check) was found and fixed; snapshot no
  longer solves impossible FK tasks.

## Verifier / interface failures (prior Phase 3)

* Empty/unparseable model content: 17→6 native, 17→0 verifier after JSON mode + retry.
* Provider empty-content API errors remain; they are recorded as API failures, not
  model decisions.
* Verifier loses one success on the unsupported trigger because it correctly returns
  UNKNOWN; this is safety, not a defect.

## Competitor failures

* Fast Downward: no PDDL encoder → UNTESTED.
* OR-Tools: no CP-SAT task model → UNTESTED (smoke passes).
* Mini-SWE-Agent: no adapter → UNTESTED.

## Safety

* Zero observed unsafe execution.
* Zero observed false SAFE.
* No simulation fidelity regression on supported SQLite/Git tasks.
* The fk verifier defect was corrected before final Phase 4 claims.

## Coverage

The 30 tasks are SQLite/Git variants; no filesystem/service/cross-system/adversarial
tasks. This limits generalization.
