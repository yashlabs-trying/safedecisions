# Observation through execution

scripts/phase9_client.py captures a private fixture fingerprint plus file identities, timestamps and process handles before planning, rechecks before dispatch, compares predicted and observed effects and checks again around final verification. Only host-selected tasks and trusted event hooks exist inside execute. The public submit boundary accepts neither receipts nor actions. The worker never restores a plan from disk.

| System | What the worker checks | Residual exposure |
|---|---|---|
| SQLite | Source image compared using serialize after BEGIN IMMEDIATE before DDL, transaction rollback, FK and integrity verification | A database transaction cannot lock Git, files or services. No live shared DB support. |
| Git | refs, HEAD, status, staged entries, file contents, conflict markers, consumer and ancestry | Git locks individual operations. No lock spans the entire check and cherry-pick. |
| Files | link type and count, identity, size, timestamp, content fingerprint, exclusive staging and replacement | Replacement is not conditional on prior inode. A hostile same-user writer can race it. |
| Services | child handles, pid and exit status, prebound loopback ports, readiness and final invoice rows | No authenticated service identity or pidfd handoff. A dependency can die after observation. |

The scope is disposable, exclusive ownership. Caller-selected roots, arbitrary repository execution and unattended changes remain disabled in the v2 request language. Hostile changes during hashing, before the first baseline, after the last check, inside an operation or while refreshing the next checkpoint are not safely covered. In particular, sampling unrelated state after a write can adopt drift. This prevents closing C01 universally. See [SQLite transaction scope](https://www.sqlite.org/lang_transaction.html).
