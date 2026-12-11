# Execution Guard

## Policy

```
receive receipt + action/plan
  → verify self-digest, version, engine/model/action/state/policy
  → recompute relevant fingerprint and compare to receipt
  → refuse if not VALID or verdict != SAFE
  → execute in a controlled native environment
  → observe result and compare to predicted_digest
```

The guard never converts `UNKNOWN` to ALLOW. Unsupported actions/triggers are refused
or require an explicit native rehearsal/review.

## SQLite (atomic within one connection)

`guarded_sqlite_execute` performs `BEGIN IMMEDIATE`, recomputes the fingerprint inside
the transaction, revalidates, applies the action, commits, and compares the observed
projection to the prediction.

* A concurrent writer is blocked (tested with a second connection, `timeout=0`).
* Residual race is limited by the database lock; this is a real atomic boundary for
  the documented single-connection usage.

## Git (not atomic)

The guard recomputes refs/index/worktree/policy immediately before the Git action and
refuses on mismatch, but check and action are **not one transaction**. Another process
can change refs or the worktree between them. This residual race is documented; no
custom locking was built.

## Cost (measured)

| Guard | Mean cost | Compared with native action |
|---|---:|---|
| SQLite fingerprint + revalidate | 0.33 ms | **53× a 6.2 µs update** |
| Git fingerprint + revalidate | 32 ms | ~1.6× a 20.5 ms commit; ~0.6× a 54.9 ms merge |
| Model revalidation (cached model digest) | <1 ms in-memory | — |

Therefore mandatory per-action guards are inappropriate for cheap SQLite updates and
Git file edits. A workload-appropriate policy:

* SQLite single-row update: use native constraints directly; no receipt/guard per row.
* SQLite high-consequence migration/transaction: guard the whole transaction.
* Git: guard before merge/commit (expensive), not before file writes.
* The agent benchmark intentionally did **not** run the 0.33–32 ms guard on every
  step; it used SafeDecisions verification (in-process model check) instead.

## Failure handling

| Failure | Result |
|---|---|
| Receipt version unsupported | UNKNOWN/refuse |
| Incomplete verification | UNKNOWN/refuse |
| State/model/action/policy mismatch | INVALID/refuse |
| Native action fails | NATIVE_FAILED (no commit for SQLite) |
| Predicted projection differs | EXECUTED with `prediction_match=false` (reported) |
| Process error | ERROR + rollback where possible |

No failure was reported as success. A mismatch does not silently update the model.
