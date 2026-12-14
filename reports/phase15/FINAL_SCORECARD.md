# Measured scorecard

[Phase 14 archive](../phase14/FINAL_SCORECARD.md) and [Phase 15 aggregates](raw/analysis.txt) describe different fresh distributions. A dash means unavailable or incomparable. Phase 15 uses F unless specified.

|Metric|Phase 14|Phase 15|
|---|---:|---:|
|Historical success and probes|63/63, 0|63/63, 0|
|Phase 14 eligible replay|48/48|48/48|
|Fresh overall|48/60|54/60|
|Fresh supported|48/48|54/54|
|Held-out topology|—|36/36|
|Previously unsupported objectives solved|—|54 missing-menu instances, one objective family. No historical refusal converted to verified repair in this test|
|Automatic model construction|—|54/54 eligible|
|Relevant entity state and guards|—|246/246|
|Dependency precision and recall|—|240/240 each|
|Action effects before and after calibration|—|195/207 and 207/207|
|First execution correct after modeling|48/60|54/60|
|Unfamiliar wording exact including refusals|16/20|16/20 on different prompts, 8/12 supported|
|Preservation|60/60|60/60|
|False VERIFIED|0/48|0/54|
|Withheld or UNKNOWN|12/60|6/60|
|Physical exploration|12|72|
|Construction excluding discovery|—|4.81 ms total lowering, 3.62 ms native compile or lookup|
|Compiled size|—|48,684 serialized input bytes total, resident object size unavailable|
|Warm grounding median|—|1.598 µs|
|CPU seconds/success|0.0442|0.2350|
|Wall seconds/success|0.0327|0.2724|
|Model tokens/success|0|0|
|Shared Python peak KiB|106,920|28,136|
|Stable single-worker throughput ratio vs control|0.9116|1.0741 identical binary control|
|Median episodes/s, disabled and control|—|235,622 and 207,240|
|Production LOC added|0|0|
|Mandatory dependencies added|0|0|

Native transitions used zero tokens. Paid inference cost was $0. The matched real baseline used 327 exploration attempts including 219 actuations. F saved 78.0% by attempts or 67.1% by actuations. Warm grounding cleared 3×. Initial prediction and unfamiliar supported wording missed 95%.
