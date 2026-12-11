# Real-World Fidelity

## Independent oracles

* **SQLite** (real in-memory DB, FK enforcement on): actions executed/dry-run by
  SQLite, projections compared to the Graph IR.
* **Git** (real temporary repositories with two worktrees): actions executed by Git,
  head/worktree projections compared.

No simulator was used as its own oracle. Predictions come from the Rust engine; truth
comes from SQLite/Git.

## Aggregate fidelity

| Domain | Success comparisons | Success matches | State projections compared | State matches | UNKNOWN |
|---|---:|---:|---:|---:|---:|
| SQLite (40 tasks, initial state) | 1,575 | **1,575** | 224 | **224** | 225 (triggers) |
| SQLite (4-state learning dataset) | 280 | **280** | 65 | **65** | 0 |
| Git (40 tasks) | 1,080 | **1,080** | 880 | **880** | 0 |
| **Total** | **2,935** | **2,935** | **1,169** | **1,169** | 225 |

Held-out only:
* SQLite: 630/630 success, 91/91 state (16 tasks).
* Git: 432/432 success, 352/352 state (16 tasks).

Prediction accuracy on compared supported transitions: **100%**. This is on declared
supported semantics, not a claim about arbitrary SQL/Git.

## Unknown behavior

* SQLite triggers (5 tasks): every sampled transition is `UNKNOWN` (225), never SAFE.
* Unknown action labels are rejected (`not_an_action()`).
* No unsupported operation was silently mapped to a permissive interpretation.

## Discrepancies found (and fixed)

The fidelity loop found real defects that the original unit tests did not:

1. **Core unary constant folding** dropped `-`/`!`, so `-1` became `1` and `!x`
   became `x`. This caused 15/280 model/native mismatches in the multi-state dataset.
   Fixed; regression tests `tests/expr_semantics.rs`; all suites re-run.
2. **SQLite slot-allocation contract** was not enforced by the native adapter
   (inserting into an occupied model slot still inserted a new SQL row). Clarified the
   adapter contract; DB constraints still checked by SQLite.
3. **Git merge precondition** rejected merges that Git treats as no-ops when the
   worktree is dirty. 5 mismatches; fixed by conditioning cleanliness on files the
   merge would actually change and preserving worktree contents on no-op files.
4. **Git goal metadata** in the harness used the wrong value for `merge_avoid`;
   corrected. This was a harness bug, not a model bug.

## Assumption failures (documented, not hidden)

`ADVERSARIAL_VALIDATION.md` shows:
* With `PRAGMA foreign_keys=OFF`, native delete-parent succeeds while the model says
  UNSAFE. The model assumes FK enforcement; a production importer must observe and
  reject/UNKNOWN this configuration.
* With a stale observation (environment mutated behind the model), the model predicts
  UNSAFE while the real system allows the action. Verification is only valid for the
  observed state; receipts/revalidation are required before acting.

These are **not false SAFE** verdicts: the engine did not approve a violating action
under its stated model. They are environment-assumption failures that Phase 2 must
address with drift detection/receipts.

## Limitations

* Supported semantics are narrow (fixed schema/Git model), frozen task definitions.
* No NULL text, triggers, arbitrary SQL, rebase/cherry-pick, concurrent actors.
* Projection is a finite set of typed fields; unrelated DB/Repo state is not compared.
* 100% is within this declared scope, not a general model-fidelity claim.
