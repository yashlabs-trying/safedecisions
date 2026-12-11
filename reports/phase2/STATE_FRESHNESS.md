# State Freshness

## What is fingerprinted

Only decision-relevant state is included. No timestamps or file sizes are used as
freshness evidence.

**SQLite** (`sqlite_fp`):
* schema of relevant tables/indexes (`sqlite_master`),
* trigger definitions (separately, to classify semantic drift),
* `PRAGMA foreign_keys`,
* projected rows of relevant tables,
* policy digest (FK required, triggers disallowed, protected tables).
Sub-digests: `schema`, `triggers`, `fk`, `rows`, `policy`, `overall`.

**Git** (`git_fp`):
* HEAD of each branch (refs),
* index entries for relevant files (`git ls-files -s`),
* worktree content hashes of relevant files,
* protected-path policy digest.
Sub-digests: `refs`, `index`, `worktree`, `policy`, `overall`.

An unrelated SQLite table or an unrelated untracked Git file does **not** change the
fingerprint (tested), avoiding unnecessary invalidation.

## Drift classes

| Class | SQLite evidence | Git evidence | Response |
|---|---|---|---|
| `NONE` | identical overall digest | identical | receipt remains valid |
| `state` | row changes | refs/index/worktree changes | re-observe/rebuild state; invalidate receipt |
| `structural` | table/column/index schema changes | (schema is fixed) | recompile model |
| `semantic` | trigger added/removed, FK enforcement changed | (not modeled) | invalidate model/UNKNOWN |
| `policy` | protected-policy digest changed | protected-policy digest changed | invalidate decisions under old policy |

FK-off is classified `semantic` (and fails the receipt's `fk_required` assumption).
Trigger addition is classified `semantic` (model may be unsound).

## Measured overhead

From `reports/phase2/raw/drift_receipts.json`:

| Domain | Fingerprint + revalidate (mean) |
|---|---:|
| SQLite | **330 µs** |
| Git | **32 ms** |

SQLite is ~53× the 6.2 µs native action; Git is ~0.6× a commit and ~0.6× a merge on
average. Therefore freshness checks should not run before every cheap action; they
belong before high-consequence native operations (merge/commit) or as an explicit
policy.

## Limitations

* Git fingerprint uses Git subprocesses; packed refs/odd repositories may need
  additional handling.
* SQLite fingerprint covers the documented schema pattern; arbitrary triggers/DDL are
  unsupported and must yield UNKNOWN.
* File contents are hashed; very large files increase cost linearly.
* No authenticated fingerprint; trust boundary is the local user/process.
