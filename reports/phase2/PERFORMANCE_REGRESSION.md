# Performance Regression

## Core is unchanged

No Rust source file was modified in Phase 2. The binary is byte-for-byte the Phase 1
binary (1,505,192 bytes); dependencies remain `serde`/`serde_json`; 36 tests and
900,000 differential transitions still pass. Therefore the Phase 1 measurements apply
unchanged:

| Metric | Phase 1 |
|---|---:|
| Sparse 10k/1 | 8.9 µs, 98k–112k TPS |
| Integer aggregate 10k/1 | 111k TPS |
| Global real aggregate 10k | ~3.3k TPS |
| Dense n=100/100 | 16.9–22.4 µs, **0.87× reference** |
| Fork | 0.08–8.6 µs |
| Core task memory | +4% vs baseline |

No optional Phase 2 code runs on the Rust hot path. Fingerprints, receipts, routing,
and agents are Python preparation/validation only.

## Dense investigation (Phase 2.8)

The dense gap remains (0.87× reference at n=100/100). Measured contributors:

* effects are evaluated before the dense decision (unavoidable),
* COW fork + scratch/epoch bookkeeping,
* changed-slot marking and counters,
* full rule evaluation itself is already reference-like.

The Phase 1 adaptive threshold (25% of slots) already makes dense ~1.2× faster than
the old incremental path. Further improvement would require a separate dense kernel or
skipping statistics that differential tests depend on. Given the tiny absolute gap
(≈2 µs at n=100) and no agent-task evidence that dense execution is a bottleneck,
the fix is **DEFERRED**. Sparse gains were not traded away.

## Optional-feature overhead

* Disabled/unused: zero (not linked).
* Enabled guard: 0.33 ms SQLite / 32 ms Git per check (reported); not used per step.
* Agent harness: model inference dominates; simulator verification is milliseconds.

## Verdict

**No core performance regression.** Dense remains a known, bounded miss (0.87×
reference) with no demonstrated end-to-end impact.
