# Knowledge Accumulation

- Curriculum cold vs persistent memory: discovery actions per environment 89.5 → 9.9 (≈9× reduction), wall 4.86s → 0.095s, reuse 52/60, complete trajectories 54/60 cold vs 56/60 memory (no accuracy regression).
- Observation reduction is real but attributable to **exact/parameterized caching + validation**, not Stitch abstractions. The exact-cache baseline is mandatory and included: 18 reuses, 2.83s; parameterized schema reuse: 41 reuses, 0.82s.
- Memory growth: final permanent entries 14–32 in these runs; rule bytes stored; candidate validation cost dominates warm path (29.2 actions average). Persistent JSON/pickle memory survives process restart in the experiment.
- Negative transfer: 50 rejected candidates in parameterized run, 74 in persistent; validation rejected stale/cross-mechanism candidates. However 6/6 changed-mechanism environments still fail and no autonomous invalidation from unobserved drift is demonstrated.
- Accuracy did not improve over cold on mechanisms; memory made construction cheaper, not more correct. It does not yet demonstrate "becomes more capable" beyond caching.
