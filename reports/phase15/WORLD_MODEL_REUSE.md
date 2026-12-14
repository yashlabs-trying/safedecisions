# Reuse and invalidation

The [native example](../../examples/model15.rs) retains at most 16 immutable Programs keyed by exact serialized IR within the current binary. Compiled action labels are positional. The driver binds concrete names and command parameters separately for each episode. No permission, success assertion or actuator encoding comes from the cache. Changing a default, prerequisite or goal changes the compiled key. Installation of a new binary discards every entry.

The [supplementary Python cache](../../experimental/phase15/reuse.py) uses a 16-entry exact tuple of format version, entity, ordered names, kinds, activation state, parents, opacity and calibrated encoding. It is a diagnostic, outside the primary path. The post-freeze test moved each eligible fixture to a different directory, rescanned it, rebound the existing compatible action template and verified the resulting trace. The binding assumes a stable actuator contract. It is invalid under a hidden encoding change.

| Measured component | Cold | Warm | Ratio |
|---|---:|---:|---:|
| Grounding from current facts, 54 cases, median per call across repeated batches |8.269 µs|1.598 µs|5.18×|
| Native compile or exact input hit, 41 cold misses and their next hits |66.03 µs|0.437 µs|151×|
| After one real transition, rebuild versus default-only update |38.70 µs|5.77 µs|6.70×|

The last diagnostic includes structural equality checking and replacement of changed variable defaults. A full rescan still took a median 2.765 ms. Different probes used different host loads. The warm results clear the 3× target for those components. No 3× end-to-end improvement was shown. The primary benchmark interleaved arms sharing the native process. F had 42 hits among 54 calls. Its total is neither a fully cold nor a fully warm measurement.

The [relocation study](raw/reuse.json) retained 54/54 outcomes (Wilson 93.36–100%). [Incremental checks](raw/incremental.json) compared all changed IRs against fresh lowering. [Sustained execution](raw/sustain.json) sent 5,000 additional requests cycling through 54 graphs. The first and final blocks of 500 took 81.37 and 70.89 ms. Entries stayed at 16. Python peak stayed at 28,452 KiB and native high-water memory rose from 3,720 to 3,784 KiB. This is evidence of bounded entries over one run, not an unbounded-lifetime memory guarantee.
