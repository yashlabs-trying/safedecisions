# Phase 7 Scaling Results

## Native assignment

| Entities | Product | CP-SAT |
|---:|---|---|
| 250 | 5.04 s (Phase 6) | 6.78 s |
| 500 | **3.09 s total** (Phase 7; 32.5 ms engine) | UNKNOWN at 10 s |
| 1,000 | UNTESTED | UNKNOWN at 10 s (Phase 5) |
| 10,000 | UNTESTED | UNTESTED |

The 500-workload Phase 6 time of 52.6 s was dominated by action-label lookup/action-ID
resolution. Carrying compiled IDs and resolving only needed labels reduced it to
3.09 s (17x). Compile time is 2.92 s; engine planning is 32.5 ms.

## Other classes

Weighted assignment, capacity-constrained flow, multi-resource, dependency scheduling,
and sequential real-state scaling were not run. No single curve covers those classes.

## Targets

* 250 <1 s: **not met** (5.04 s measured before the fix; not re-run after).
* 500 <3 s: **not met** (3.09 s, near target).
* 1,000 <10 s: **UNTESTED**.
* 10,000 bounded: **UNTESTED**.
