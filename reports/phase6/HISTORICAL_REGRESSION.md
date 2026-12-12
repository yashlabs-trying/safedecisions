# Historical Regression

## Phase 4 SQLite/Git

* 30 tasks, same suite and labels.
* New binary: **21/30 solved**, **34 native operations**, **4.55 s** total.
* Frozen Phase 4 report: 21/30, 34 ops, 10.7 s (different measurement session).
* No previously solved task was lost; no unsupported task became falsely supported.

## Phase 3 sealed deterministic suite

* 30 tasks.
* New binary: **22/30 solved**, **34 ops**, **5.51 s**.
* Frozen Phase 3 native-search result: 22/30.

## Safety/fidelity

* 10,000 transition cases: 0 mismatches.
* 165/165 mutations rejected.
* No unsafe execution or false SAFE observed.

## Scope

Phase 3/4 SQLite/Git specs do not match the assignment schema, so they continue through
the general planner. Their deterministic behavior is preserved. Strong-model and
cross-system regressions remain UNTESTED.
