# Failure Atlas

## Planner failures (Phase 4 suite, 9/30)

* 7 proven no-plan tasks.
* 2 UNKNOWN tasks (unsupported trigger semantics).
* No solvable task failed (21/21 solvable solved).
* No unsafe execution; no false SAFE.

## Snapshot failures (9/30)

* SQLite: 7 failures, matching the planner's no-plan/unknown set; SQLite success equal
  (8/8 solvable).
* Git: 2 failures (2 protected/impossible tasks), matching the planner; 13/13 solvable
  Git tasks solved after the worktree-preservation fix.
* The earlier Git adapter used `git clone` + `worktree add`, which rebuilt from `HEAD`
  and discarded uncommitted worktree changes. It was replaced by filesystem copies with
  worktree metadata relocation.
* `fk_block` verifier bug (missing FK-column check) was found and fixed; snapshot no
  longer solves impossible FK tasks.

## Fast Downward failures / exclusions

* 7 tasks were not encoded: 5 Git merge tasks (conditional merge semantics not
  modeled) and 2 protected/impossible tasks (excluded rather than given a goal).
* The 8 encoded Git tasks were all solved; no Fast Downward failure was observed.
* No SQLite PDDL was written.

## Verifier / interface failures (prior Phase 3)

* Empty/unparseable model content: 17 -> 6 native, 17 -> 0 verifier after JSON mode +
  retry.
* Provider empty-content API errors remain; they are recorded as API failures, not
  model decisions.
* Verifier loses one success on the unsupported trigger because it correctly returns
  UNKNOWN; this is safety, not a defect.

## Competitor failures

* Fast Downward: tested on 8 Git tasks; merge/protected/SQLite not encoded.
* OR-Tools: no CP-SAT task model -> UNTESTED (smoke passes).
* Mini-SWE-Agent: no adapter -> UNTESTED.

## Safety

* Zero observed unsafe execution.
* Zero observed false SAFE.
* No simulation fidelity regression on supported SQLite/Git tasks.
* The fk verifier defect was corrected before final Phase 4 claims.

## Coverage

The 30 tasks are SQLite/Git variants; no filesystem/service/cross-system/adversarial
tasks. This limits generalization.
