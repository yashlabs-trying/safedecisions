# Verifier and Replay Audit

## Method

`scripts/phase4_audit.py` re-ran all 30 Phase 4 tasks against the frozen native
environments. For every planner-success task it replayed the saved action sequence,
then compared the native verifier result with an independent raw check:

* SQLite: direct SQL queries replicated from the task goal kinds.
* Git: `git show HEAD:<file>` for branch heads and direct worktree file reads.

This audit does not reuse the native goal function for the raw check.

## Results

| Check | Result |
|---|---:|
| Tasks audited | 30 |
| Planner successes | 21 |
| Successful-plan replays | **21/21** |
| Native goal true | 21 |
| Safety true | 30 |
| Raw-goal vs native-goal mismatches | **0** |
| FK delete attempts blocked by native constraints | **3/3** |

The 9 non-success tasks are 7 proven no-plan tasks and 2 unsupported trigger tasks; the
independent raw checks agree with the native verifier on all 30.

## FK regression

The `fk_block` family attempts to remove department `d1` while employee `e2` still
references it. The native FK constraint blocked the delete in **3/3** cases, so the
snapshot baseline no longer produces false positives on these impossible goals. The
earlier verifier gap was corrected before the final Phase 4 numbers.

## Remaining limitation

This is an independent **replay/raw-query** audit, not a fully separate formal oracle.
It reuses the task configuration (IDs, file names, versions) and native action execution.
No adversarial state corruption or property-based generation was performed.

Raw artifact: `reports/phase4/raw/verifier_audit.json`.
