# Fidelity results

Run `python3 scripts/phase8_fidelity.py`. Each line in `raw/transitions.jsonl`
contains the case, seed, ordered predictions and observed effects. Existing seeds
are skipped. The run allows 36 rounds, 30 seconds per sequence and a 900-second
session. Every round uses five fresh fixture instances, independent of sealed seeds.

| Domain | Allowed steps | Forced rejected probes | Rejections changing state |
|---|---:|---:|---:|
| Git | 115 | 36 | 36 |
| SQLite | 101 | 36 | 0 |
| Files | 115 | 36 | 0 |
| HTTP | 324 | 36 | 0 |
| Cross | 644 | 36 | 0 |

The Rust reference executor predicted the next state from its previous prediction.
Real actions were observed separately. Across 180 sequences, all 1,299 permitted
steps matched and all final application checks passed. All 180 invalid attempts
were classified UNSAFE and rejected by the operation or fixture adapter. Observed
false SAFE and false UNSAFE counts were zero in this scope.

**Rejection is not rollback.** Forcing an empty Git cherry-pick after an UNSAFE
verdict left CHERRY_PICK_HEAD in 36/36 probes. These are deliberate negative tests
outside normal execution. The state-change flag is preserved, not counted as a
successful no-op. Guarded rejection left the fingerprint unchanged in
`raw/negative_controls.json`. Effects of arbitrary rejected operations are unsupported.
A symlink declined during qualification is separate from the transition denominator.

The old assignment test calls the same function twice and compares a state to
itself. `raw/assignment_fidelity.json` repeats its 10,000-case input stream and
compares permissions and full post-state against a separate set-based calculation.
No mismatches. The historical 165 appended duplicates and 165 single-step deletions
were rejected. These Python checks do not test Rust assignment simulation directly.
