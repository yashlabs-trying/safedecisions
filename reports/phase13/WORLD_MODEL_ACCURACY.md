# Prediction before and during correction

| Model | First correct / attempted | Online correct / attempted | Supported after observation |
|---|---:|---:|---:|
| Frozen, unconditional increment |297/546|297/546|no verification|
| Refresh with fixed midpoint limit |428/546|428/546|no verification|
| Repaired Phase 12 with independent final readback |516/546|516/546|546/546|
| Full ranked correction |521/546|498/513|546/546|
| On demand |428/546|470/529|546/546|
| Optional neural proposals |untested|untested|disabled|

All first forecasts precede the group's operational confirmations. Discovery is allowed first. They are not all unseen queries. State refresh has no stale-state disadvantage to repair in this benchmark because every query supplies its initial revision. Phase 12 readbacks are final observations outside the learner. The experiment does not compare two equally expressive continuously trained models.

Each observation records its action input, resulting state, time and remaining family size in [the raw logs](raw/final.jsonl). The only rule component revised is the possible threshold. Observed exceptions can eliminate every candidate. That occurred in 15 of 42 sessions. The engine then relies on exact observations or abstains. It does not learn a universal exception rule. The discovery time is a setup cost, not a time to a proven world model.

Of 25 initially incorrect forecasts, nine became correct online. Sixteen remained wrong or unknown, while 32 initially correct forecasts became wrong or unknown. Online conditional accuracy rose to 97.08% while correct answers fell to 498 of 546 supported requests. The full arm made 15 online errors and abstained 33 times on supported inputs. Handling those 15 errors used 17 extra step observations and 89.45 ms including prediction and confirmation. Phase 12 had 30 errors costing 30 complete readbacks and 198.43 ms. Exact repeated erroneous (revision,length) requests within an epoch numbered three versus zero. No rate is inferred from that small count.

Among starts unseen by both discovery arms each got 178/184 right. Some later steps could still be familiar. The paired difference across all supported cases is +0.92 percentage points with a configuration bootstrap 95% interval of −2.20 to +3.85. Evidence supports useful reuse and limited threshold learning. A gain in generalization remains unproven.
