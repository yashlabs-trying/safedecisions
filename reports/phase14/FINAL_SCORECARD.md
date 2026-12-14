# Measured scorecard

Historical columns use the same 63 requests. Fresh columns compare the Phase 13 assistance adapter C to the full Phase 14 policy F on the 60 paired sealed requests. Phase 13 had no existing score on these new tasks. The new system bypassed Qwen on all supported objectives. All measurements are from the laptop.

| Metric | Historical Phase 13 E replay | Phase 14 arithmetic delegation |
|---|---:|---:|
| Verified first and final task success |25/63 (39.68%)|63/63 (100%)|
| Incorrect first choices |38|0|
| Exploratory operations |145|0|
| Tokens / success |180.44|0|
| Calls / success |2.52|0|
| CPU s / success |16.28|0.0099|
| Wall s / success |4.22|0.0093|

Historical Wilson intervals are 28.53–52.02% and 94.25–100%. Deterministic selection retaining exactly the old simulation also achieved 63/63 but still used 145 probes. Only the direct route clears the sub-100 target. The model's own replay remained at 25/63.

| Fresh metric | C, Phase 13 assisted | F, full Phase 14 |
|---|---:|---:|
| Optimal first and final |23/60 (38.33%)|48/60 (80.00%)|
| Supported subset |23/48|48/48|
| Unsupported workload |12/60|12/60|
| Appropriate refusal |9/12|12/12|
| Semantic interpretation |not elicited|60/60 within language, 16/20 on separate wording test|
| Measured preservation |60/60|60/60|
| Correct dispatch including refusal |no dispatch policy|60/60|
| Deterministically solved |0 delegated|48|
| Correct first real operation |33/60|48/60|
| Ready after execution |36|48|
| Exploratory callbacks |336|12|
| Physical operations excluding probes |100|132|
| Token count / verified success |277.22|0|
| Model calls / verified success |2.61|0|
| Physical prefix checks or symbolic transitions |336 callbacks|139 symbolic transitions|
| Selected verified completion precision |no equivalent selected label|48/48|
| Decision time including any selection inference |269.570 s|0.0123 s|
| Preflight and independent verification |0.929 s|0.990 s|
| CPU s / verified success |45.91|0.0442|
| Wall s / verified success |11.786|0.0327|
| Shared peak Python RSS |106,920 KiB|106,920 KiB|
| Production LOC / mandatory dependencies added |0 / 0|0 / 0|

The denominator includes unsupported tasks. The sampled F gain over unassisted A is +50.0 points (paired family bootstrap +40.0 to +61.7). Against C the difference is +41.67 points. The system met the 20-point target against A, reduced callbacks versus C by 96.43% and used no model tokens. C and F have different observation units. A had zero exploratory callbacks. All counts of predicted completion refer to executable outcomes of selected procedures, not a repetition of Phase 13's separate 588-case predictive test. The comparison does not establish a general increase in blind world-model accuracy.

For precision on 48/48 the descriptive 95% Wilson interval is 92.59–100%, for 60/60 it is 93.98–100%, and for 12/12 it is 75.75–100%. See [raw summaries](raw/summary.json), [runtime assessment](CORE_REGRESSION.md), [economic analysis](COMPUTE_ECONOMICS.md) and [benchmark limits](REAL_WORLD_BENCHMARK.md).
