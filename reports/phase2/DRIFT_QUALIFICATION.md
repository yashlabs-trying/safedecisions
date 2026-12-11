# Drift Qualification

Raw: `reports/phase2/raw/drift_receipts.json` (25 checks).

## Results

| Metric | Result |
|---|---:|
| Relevant drift tests | 11 |
| Relevant drift detected | **11/11** |
| Missed relevant drift | **0** |
| Unrelated-change tests | 2 |
| Unrelated changes incorrectly invalidating | **0** |
| Valid guarded executions | 2/2 |
| Stale/tampered/wrong-action/wrong-state receipts refused | **5/5** |
| SQLite freshness (fingerprint + revalidate) | 0.33 ms |
| Git freshness (fingerprint + revalidate) | 32 ms |

## Cases that detected drift

SQLite: row change (`state`), added column (`structural`), added trigger (`semantic`),
FK disabled (`semantic`), policy change (`semantic`).
Git: worktree change, index change, ref change (all `state`), policy change (`policy`).

## Cases that correctly did **not** invalidate

* A new unrelated SQLite table (`misc`) — fingerprint filters to relevant tables.
* An unrelated untracked Git file (`notes.txt`) — fingerprint filters to relevant
  files/branches.

This is selective revalidation within a declared relevance scope, not a general
dependency analysis. Adding a column or trigger to a relevant table always invalidates.

## Receipts / guards

* A fresh receipt allows execution; the SQLite guard commits and the observed
  projection matches the predicted digest.
* Row mutation after verification → `INVALID` and the guard refuses (no write).
* Tampered verdict → self-digest failure → refuses.
* Wrong action / wrong state → refuses.
* Unsupported receipt version → `UNKNOWN`; incomplete verification → `UNKNOWN`.
* Model digest change → `INVALID`.

## Concurrency

SQLite: the guard uses `BEGIN IMMEDIATE`; a second writer with `timeout=0` is blocked
(tested). This makes check+apply atomic **for this connection/database**.

Git: no atomic check-and-execute; a second process can change refs/worktree between
the fingerprint and the Git command. The guard revalidates immediately before the
action, but the residual race remains and is documented. No custom locking was built.

## Requirement

Zero missed relevant drift in the qualified scope is met. This does not prove
correctness for arbitrary SQL/Git semantics; unsupported behavior must return UNKNOWN.
