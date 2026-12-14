# Sealed ablations

[Aggregates](raw/analysis.txt) cover 60 requests per arm. CPU and elapsed seconds include failures. RSS is shared Python high-water memory in KiB, not a marginal charge. Model jobs additionally reached 2,333,560 KiB by time -v. Every row added and removed zero production lines and added zero mandatory packages.

|Control|Verified|Probes|Wall s|CPU s|Tokens|RSS|
|---|---:|---:|---:|---:|---:|---:|
|A0 frozen interface A|0|0|1.29|1.33|0|28136|
|A1+A2+A6 known semantics C|30|0|8.86|7.83|0|28136|
|A4+A5 active D|54|72|15.13|13.24|0|28136|
|Without A3 projection|54|72|15.59|13.85|0|28136|
|Without A7 selective probing|54|738|28.79|27.26|0|28136|
|A9 optional E|54|72|297.91|1133.78|6128|77056|
|A10 F|54|72|14.71|12.69|0|28136|
|Oracle G|54|0|12.56|10.48|0|28136|
|Physical exploration|54|327|16.02|14.21|0|28136|
|Qwen B|2|0|374.27|1481.95|9104|77056|

A1 and A2 operate together. The 30 additional completions reflect the combined change from a missing menu to usable executable models. Neither has an isolated causal estimate. A6 recovered three of four earlier wording misses but still missed four of twelve unfamiliar valid requests. A4 and A5 identify a binary encoding together, yielding 24 extra completions over abstention. Independent readback improved from 195/207 prior predictions to 207/207 after checking the encoding. Only the F trajectory received this separate prediction test. Completion counts cannot supply missing per-arm prediction accuracies.

D repeats F's active path. Projection saved 2,307 transitions, selective calibration saved 666 probes, and neither sacrificed a completion. [A8 reuse](WORLD_MODEL_REUSE.md) preserved 54/54 with a 5.18× grounding speedup in isolation. Shared caching prevents attributing overall wall differences solely to reuse. Exclude neural selection, exhaustive probing and full graph expansion from the default. Keep them only as experimental controls.
