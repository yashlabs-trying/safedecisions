# Phase 52 — Local-prediction handoff audit

## Direct answers
- **Same decision with local prediction on/off:** **0/8 decisions changed**. With the Phase51 local pool enabled, all 8 worlds chose the same action sequences as Phase48 disabled; all official rewards stayed 0 for these worlds and total remained **2/20** (BY4YK+DAFD7 retained).
- **Where the new information stopped making a difference:** the planner *did receive* local predictions (Phase51 adapter substituted local rules when exact fit was empty), but local-effect ranking admitted mostly **zero-delta static rules** and predicted no reduction in goal mismatch for 7/8 worlds. Counts across the 8 audited worlds: **28 local rules, 23 zero-delta/vacuous, 5 nonzero movement**, and only **X53FB** had any legal action with predicted goal mismatch below initial (left: 11→9). In X53FB that improving action was already the centroid/Phase48 choice (`left`), so the chosen action still did not change. Y59YE/J8BRV/X388P/XMNH7/YXXD3/MCS9F/QCP42 predictions all had best next mismatch equal to initial (24,4,3,4,10,4,3 respectively), so greedy (`hidden_greedy`) found no improving action and fell back to the same centroid action (or None→quit for MCS9F/QCP42, whose rules were all zero-delta and fallback found no path). **First handoff stop:** goal-mismatch action scoring/winner selection, after predictions arrived; the deeper defect is vacuous/local rules that do not cover goal-relevant effects.
- **Targeted live probes (separate comparison, E:\ phase52/raw/targeted_probes):** Y59YE (`EAHCW`) legal `left,right,up,down` probes produced **0 visible board changes for all four actions**; J8BRV (`27VWC`) likewise **0 changes**; X53FB (`BT3GB`) probes showed gray moving horizontally (`left/right` 2 cells each) while `down` did nothing. Thus the local rules for Y59YE/J8BRV (mostly static or inferred orange/darkorange movement) **failed to transfer to legal live probes**, while X53FB's gray horizontal rule was probe-confirmed but only improved a mismatch already taken by centroid. Targeted probes were run manually as separate diagnostics; no goal was reached and no live scored solver was changed.
- **Milestone:** **not met**. No trace shows a correct local prediction changing a real action and earning a third goal; official planning remains **2/20** with both existing wins retained and no losses.

## Audit of all eight worlds (same evidence, local enabled vs disabled)
| Task | Initial wrong goal cells | Local rules (zero-delta/nonzero) | Best predicted next mismatch | Local-greedy winner / method | Centroid (Phase48) winner | Live first action | Live actions / reward | Decision changed? |
|---|---:|---|---:|---|---|---|---:|---|
| Y59YE | 24 | 4 (2/2) | 24 | up / heuristic fallback | up | up | 20 / 0 | no |
| J8BRV | 4 | 5 (4/1) | 4 | left / heuristic fallback | left | left | 20 / 0 | no |
| MCS9F | 4 | 4 (4/0) | 4 | None / none | None | none | 0 / 0 | no |
| QCP42 | 3 | 1 (1/0) | 3 | None / none | None | none | 0 / 0 | no |
| X388P | 3 | 3 (2/1) | 3 | left / heuristic fallback | left | left | 20 / 0 | no |
| X53FB | 11 | 2 (1/1) | **9** | **left / hidden_greedy** | left | left | 23 / 0 | no |
| XMNH7 | 4 | 3 (3/0) | 4 | left / heuristic fallback | left | left | 20 / 0 | no |
| YXXD3 | 10 | 5 (5/0? 4 zero +1 movement? audit JSON records 5 rules total; zero count in JSON) | 10 | down / heuristic fallback | down | down | 20 / 0 | no |

Per-world predictions, rule descriptions, centroid comparisons and action scores are in `audit8.json`; probe frames in `raw/targeted_probes/*/probe_frames.json`.

## What this rules in/out
- **Ruled out:** “planner never received local predictions.” Phase51 adapter installed local rules as the planner cache and exported 1–5 local rules per world; `audit8.json` shows those predictions evaluated for every legal move.
- **Supported:** goal mismatch is blind to no-op/static effects and local rules mostly encode zero-delta effects; even where a positive local effect exists (X53FB), the winning action coincides with centroid, so no decision changes.
- **Supported by live probes:** some local rules are overgeneralized/vacuous in the real planning context (Y59YE/J8BRV moves produced no changes), so better evidence/gating is needed before ranking can help.
- **Unresolved:** whether a non-vacuous local rule can be made goal-relevant by multi-step lookahead/probes. No third goal recovered.

## One next engineering change
Gate local rules on **nonzero supported effect** and **probe/context validation** before entering the planner, then rank with a goal-directed multi-step potential rather than one-step whole-board mismatch (zero-delta rules excluded). Test on Y59YE/J8BRV (where current moves produced no change) and X53FB (probe-confirmed gray motion): require a new live action choice and new goal before claiming success. This change is falsified if targeted probes still show no repeatable goal-relevant transition or if the verified X53FB motion cannot be composed into a goal under budget.
