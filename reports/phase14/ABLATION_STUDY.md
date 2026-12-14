# Mechanism checks

The historical baseline and the fresh menu are different distributions. Only within-study comparisons support attribution. Entries are first and final success under one proposal. All sealed arms used the same ten-way randomized interleaving and shared parent peak RSS of 106,920 KiB. Timings include failures.

| Test | Correct / total | Tokens | Probes | Symbolic transitions | Wall s |
|---|---:|---:|---:|---:|---:|
| A0 frozen historical E |25/63|4511|145|168 alternatives|105.498|
| A1 historical selection replacement |63/63|0|145|168 alternatives|1.577|
| A1 direct historical bypass |63/63|0|0|0|0.583|
| A2 fixed cost preference, validation still enforced |24/60|0|12|161|1.670|
| A2 full semantic interpretation |48/60|0|12|139|1.570|
| A3 free code control |9/20 intents|1331|0|0|72.508|
| A3 constrained code |11/20 intents|1319|0|0|68.093|
| A4 model interpretation plus model selection D |20/60|10043|0|0|497.853|
| A4 deterministic validation and delegation E |48/60|3967|12|139|196.847|
| A5 first feasible |24/60|0|12|0|1.677|
| A5 exhaustive G |48/60|0|12|312|1.618|
| A6 no dependency read |36/60|0|0|103|1.272|
| A8 full F |48/60|0|12|139|1.570|

A7 is the [separate 120-case transfer control](WORLD_MODEL_GENERALIZATION.md). No learned template cache was retained. A1 was a change in authority at selection time. No execution defect required a patch. A2 tests the priority term, with the common safety guard always enabled. A3 measures output validity in isolation. D to E changes validation and control together. The historical B intervention is the cleaner single-component comparison. E to F removes the redundant model call. A5 isolates pruning by comparing G to F. A6 isolates dependency readback. Timings are single local realizations with different call counts.

The new policy is 166 lines including documentation and blank lines at the frozen revision. Conditions share that code and existing Phase 12/13 libraries. No per-arm production fork, persistent cache or model-based action authority. Constrained inference, unchecked transfer and exhaustive search remain controls in the research harness. Zero stable-runtime source lines were added. [Source](../../experimental/phase14/policy.py) · [Raw summaries](raw/summary.json)
