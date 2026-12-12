# Phase 7 Scaling Root Cause

## Measured 500-entity pipeline

| Stage | Time |
|---|---:|
| Compile 250,000 grounded actions | 2.919 s |
| Plan command total | 3.087 s |
| Engine planning time (reported) | 32.5 ms |
| Prior Phase 6 total | 52.6 s |

The dominant prior cost was not matching. It was resolving 500 plan labels against the
program action set. The fast path initially did a linear label lookup; the fix builds a
lookup for only the labels in the plan (and later used action IDs carried from the
matched spec). The remaining dominant cost is compiling the 250k-action spec.

## Improvement

52.6 s -> **3.09 s** for 500 workloads (17x). The assignment search itself is 32.5 ms.
No CPU flame graph was captured; stage timing above is the measured evidence. Peak RSS
was not instrumented.
