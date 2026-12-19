# Phase 53 — Local rule value and short-sequence scoring audit

## Answers
1. **What each local rule adds over “board stays the same”:** Value testing on the original exploration evidence kept only **2 of 27 admitted local rules** (one in `X388P`, one in `X53FB`); **25 rules** were zero-effect/identity under this test and dropped. On the previous live targeted probes, `Y59YE` and `J8BRV` moves produced no board change, confirming those local rules did not add verified movement there. In `X53FB`, the surviving gray rule predicts `left` movement; `left` reduces predicted goal mismatch **11→9** versus identity staying at 11. This is a **correct predicted movement/improvement**, not a no-change artifact.
2. **Short-sequence scoring (`X53FB`):** at tick1, local rules + bounded depth-3 sequence search predict `left` (mismatch 11→9), exactly the action already chosen by greedy/centroid. After executing tick1, actual mismatch is 9; from tick2 onward the local gray rule predicts no sequence with mismatch below the current 9 (the real world has also changed gold/colors that the local rule language does not model), so service returns no sequence. Thus **no new decision is produced at any tick**; at tick1 both predict `left`, and at tick2+ sequence has no improving prediction rather than a different winning action. Offline replay of every first decision across the 8 worlds (`offline_compare.json`) shows **0 changed first actions**; the only X53FB trajectory actions remain `left,left,left,down...` exactly Phase48/51.
3. **Compare changes vs frozen baseline:** Frozen baseline `Phase48/51` = **2/20** (BY4YK,DAFD7). **Rule-value filter alone (R):** 0 realistic decisions changed (rules capped to 2 worlds; no new goal). **Short-sequence scoring alone (S):** tick1 X53FB same action left; 0 decisions changed elsewhere; **0 new goals**. **Both (R+S):** still 0 decisions/goals; total remains **2/20**, BY4YK+DAFD7 retained, 0 gains/0 losses. These are deterministic offline policy replays against the original learned evidence and live action histories; no separate scored runner run was needed because no decision differed (labeled diagnostic, not claimed as new official score).
4. **Milestone:** **not met**. No trace shows a correct local prediction changing a real action or earning a third goal. The verified X53FB prediction is real but action-redundant at tick1; the local language loses the effect at tick2 when other object colors/removals occur. **Next change:** extend local effect representation to multi-object/color-removal context or use the verified rule to target a second-step probe that recovers its downstream effect; success criterion remains a new action + new goal, test at X53FB tick2 first.

## Evidence table
| World | Rules before value | Rules kept (non-identity effect) | Best sequence action/pred mismatch | Live first action (Phase48/51) | Changed decision? | Reward |
|---|---:|---:|---|---|---|---:|
| Y59YE | 4 | 0 | none | up | no | 0 |
| J8BRV | 5 | 0 | none | left | no | 0 |
| MCS9F | 4 | 0 | none | none | no | 0 |
| QCP42 | 1 | 0 | none | none | no | 0 |
| X388P | 3 | 1 | none (no mismatch improvement) | left | no | 0 |
| X53FB | 2 | 1 | left / 9 (tick1); none tick2+ | left | no | 0 |
| XMNH7 | 3 | 0 | none | left | no | 0 |
| YXXD3 | 5 | 0 | none | down | no | 0 |
| BY4YK/DAFD7 | exact model unchanged | — | — | solved | no/loss | **+1/+1** |

`offline_compare.json` includes X53FB_trace tick-by-tick predictions and all rule keep/drop decisions. `phase53/local53.py` implements the value filter and bounded sequence scorer. No tasks/coordinates/hidden rules were added to solver logic; targeted probe evidence is from Phase52 raw public diagnostics.
