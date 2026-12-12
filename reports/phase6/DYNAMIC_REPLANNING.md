# Dynamic Replanning

## Result

| System | Phase 5 dynamic | Phase 6 dynamic |
|---|---:|---:|
| Product | 1/8 | **8/8** |
| CP-SAT | 8/8 | 8/8 |
| Snapshot | 0/8 | 0/8 |

Product replanning latency was 0.009-0.022 s per task; CP-SAT 0.003-0.016 s.

## Interpretation

After a slot removal, the optimized product re-solves the assignment via matching and
succeeds every time. The gain comes from eliminating permutation search.

## Not implemented

No localized repair preserving unaffected assignments was implemented. This is a
**clean-state replanning wrapper**, not in-place incremental recovery. Preserved versus
changed assignment counts, stale-receipt invalidation, and localized repair latency are
**UNTESTED**.

## Constraint

The event model removes one slot before replanning; it does not simulate concurrent
drift, process shutdown, or multi-stage failure.
