# Phase 13 scorecard

The first panel replays the opened historical split. The next two compare the repaired Phase 12 baseline and isolated Phase 13 candidate under identical new tasks. All counts are observed. The stable runtime acquired zero new source lines and zero dependencies. Native operations used zero tokens.

| Historical 350 cells | Phase 12 | Phase 13 |
|---|---:|---:|
| First exact |347/350|347/350|
| VERIFIED before readback |350 original, 0 repaired|0|
| False VERIFIED before readback |3 original, no repaired certifications|no certifications|
| Corrected exact, precision and coverage |350/350|350/350|
| Corrected UNKNOWN |0/350|0/350|
| Additional confirmations |361|350 (−3.05%)|
| Redundant calls eliminated |0|11|
| Training probes |313|313|
| Acquisition ratio to E |2.38×|2.38×|
| First forecast µs per cell |23.05 original F|14.80 repaired symbolic|
| Warm read µs per cell |14.18 runtime query|0.53 raw dictionary only|

The historical read paths have different checks. Raw lookup is not an end-to-end comparison. The corrected 95% Wilson interval is 98.91–100% and the error interval is 0–1.09%.

| Sealed workflows | Repaired P12 with full readback | Full P13 |
|---|---:|---:|
| First exact |516/546 (94.51%)|521/546 (95.42%)|
| Corrected accuracy and VERIFIED precision |546/546|546/546|
| Coverage |546/588|546/588|
| Incorrect VERIFIED |0/546|0/546|
| UNKNOWN |42/588|42/588|
| Training probes |304|168 (−44.7%)|
| Additional confirmations |546 full paths|290 unit steps|
| All operational calls |850|458 (−46.1%)|
| Total physical steps |1084|458 (−57.7%)|
| Independent grading |588 shared|588 shared|
| Fully reused trajectory accuracy |no such path|301/301|
| Evidence lookup |not separately instrumented|2.00 µs|
| Forecast batch / eligible request |37.94 µs|6.97 µs|
| Cold cost / verified decision |9.02 ms|4.57 ms|
| Warm confirmed trajectory |not measured in fresh P12 arm|12.04 µs|
| Parent peak RSS |23,944 KiB shared|23,944 KiB shared|

| Paired Qwen conditions | D, Phase 12 | E, Phase 13 |
|---|---:|---:|
| First action, complete and final |25/63|25/63|
| Recovery |no retry|no retry|
| Physical exploratory actions |402|145 (−63.9%)|
| Alternatives |168|168|
| Planning cost per alternative, amortized over all tasks |45.21 ms|12.61 ms|
| Tokens per verified success |180.44|180.44|
| Seconds per success |10.961|10.975|
| Model peak RSS |1,891,544 KiB shared|1,891,544 KiB shared|

The historical 6/16 Qwen result used different tasks and cannot be compared directly. P13 versus P12 first accuracy on the new split differed by +0.92 points (configuration bootstrap 95% −2.20 to +3.85). For both, final precision is 99.30–100% and errors 0–0.70% by Wilson. Reuse accuracy is 98.74–100%. Agent success intervals are 28.53–52.02%. Measurements and caveats appear in [accuracy](BLIND_BENCHMARK.md), [economics](COMPUTE_ECONOMICS.md), [agent study](SMALL_MODEL_INTELLIGENCE.md) and [raw data](raw/).
