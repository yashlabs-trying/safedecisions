# Replay from 804474a

Phase 12 was read from the committed source, protocols, reports, issue history (the latest earlier issue ledgers are in phases 9 and 10), raw JSON, logs and verification script. Reproduction used fresh fixture calls. No response in this phase becomes blind again by rerunning it.

| Matched measurement | Archived | Rerun |
|---|---:|---:|
| Original F, correct and covered |347/350|347/350|
| False VERIFIED |3|3|
| Random E at ceiling 50 per configuration |746 probes, 347 correct|746 probes, 347 correct|
| Active F at ceiling 25 |313 probes, 347 correct|313 probes, 347 correct|
| Repaired observations |361|361|
| Correct and verified after readback |350/350|350/350|
| Warm SQLite and file speed ratio |24.9–68.5×|24.2–155.3×|
| Rust release tests |68|68|
| Phase 12 tests |10|10|

The ratio 746 / 313 = 2.3834 is the acquisition count ratio at two chosen caps that happened to yield 347 correct. It is a 58.04% reduction. It does not measure elapsed speed or sample complexity at a guaranteed accuracy. Both arms saw the same evaluation cases. E at its larger historical budget abstained more. The archived neural priors were reused with discovery from 8bce713. No new Phase 12 proposal inference or replay of the old 80 agent prompts was performed. The historical $0 and agent scores are archive checks only. The independent new model trial is separate.

The 16 deterministic configurations use a mixture of SQL, disposable files and procedural transitions. Some file fixtures compute the transition before writing its output. The disjoint holdout cells share action rules. The two stochastic environments do not enter this denominator. A 95% Wilson interval for 347/350 is 97.51–99.71%, for 350/350 it is 98.91–100%. These intervals are descriptive under clustering.

See [replay](raw/historical.json), [repaired replay](raw/posthoc12.json), [timings](raw/repeat12.json), [tests](raw/tests.txt), [release tests](raw/core/tests.txt) and [commands](REPRODUCE.md).
