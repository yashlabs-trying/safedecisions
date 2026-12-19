# Phase 51 — Local-effect learning verdict

**Lead result:** on identical exploration observations, the local-effect learner produced surviving rules in **8/13 empty-model worlds** and correctly predicted a held-out last exploration transition's local controlled/target-cell effect in the same **8/13** — including `Y59YE`, whose whole-board transition accuracy was **0/10** while its local effect accuracy was **1.0** and held-out local prediction was correct. This confirms that whole-board all-or-nothing filtering hid locally valid mover effects in at least some worlds. **However, this local improvement changed zero real public decisions and earned zero official goals:** the live planner still scored **2/20**, retaining BY4YK and DAFD7 and losing none. The 13 empty-model worlds are listed below; targeted live object probes were **not run**, so any gain from evidence rather than learning remains **UNRESOLVED**.

## 1. Transition-4 replay (six worlds from Phase50 funnel)
`transition4_audit.json` compares each prefix-3 survivor's predicted changed cells at action 4 with actual changed cells:
- `2MF5W`: action4 actual 2 changed cells; surviving rules predicted 2 cells, but had 1 extra prediction and 1 missed actual cell → genuine whole-board failure (not only unrelated background; local fit still found 0 rules).
- `C5ADN`: action4 actual 0 changes; multiple surviving prefix rules predicted 0 and matched exactly (including 12 prefix survivors), so action4 did not kill them by an unrelated change; loss occurs at evidence/fitting later or candidate-set changes.
- `MCS9F`, `XMNH7`, `YXXD3`: action4 actual 0 changes; prefix survivors predicting no change match whole board; no unrelated background change explains loss at action4.
- `X388P`: action4 actual 0 changes; prefix survivors predicted 8 changed cells → correctly rejected.
Thus transition-4 “loss” is a mix: genuine wrong predictions (2MF5W), no-change transitions, and later candidate/rejection effects—not a single profile where one unrelated background cell killed an otherwise correct rule. The larger cross-world local discrepancy appears elsewhere (`Y59YE` local1.0 vs whole0/10).

## 2. Local learner vs existing learner on identical exploration observations
`phase51/local.py` generates candidate color-mover + contact-overlap rules from public observations and scores consistency only over cells belonging to the controlled/target colors, ignoring changes to unrelated objects/background. On all 13 empty-model worlds (`local_eval.json`):
| Task | Local rules surviving | Best local cell acc | Held-out last transition local-correct |
|---|---:|---:|---|
| 2MF5W | 0 | 0 | no |
| C5ADN | 0 | 0 | no |
| J8BRV | 5 | 1.000 | **yes** |
| MCS9F | 4 | 1.000 | **yes** |
| Q42JF | 0 | 0 | no |
| QCP42 | 1 | 1.000 | **yes** |
| X388P | 3 | 1.000 | **yes** |
| X53FB | 2 | 1.000 | **yes** |
| XKZMV | 0 | 0 | no |
| XMNH7 | 3 | 1.000 | **yes** |
| Y59YE | 4 | 1.000 | **yes** (whole-board 0/10) |
| YRBTZ | 0 | 0 | no |
| YXXD3 | 5 | 1.000 | **yes** |
Totals: **8/13 rule present**, **8/13 held-out local prediction correct**; no candidate for 5 worlds (`2MF5W,C5ADN,Q42JF,XKZMV,YRBTZ`). These are offline diagnostics (no live probes, no answers).

## 3. Freeze, live 20-task run and causal levels
Frozen change: `phase51/adapter.py` substitutes local-effect rules **only when exact whole-board exploration fit is empty**; otherwise Phase48 greedy+fallback remains unchanged. All 20 ran live under the same Phase48/49 runner/100-action ceiling (`raw/planning_local`, 0 timeouts, sum wall 21.45 s).

| Level | Count / result |
|---|---|
| Usable local rule appeared (13 empty worlds) | **8/13** |
| Correct live prediction on a previously untested transition | **0** new live planning transitions changed/earned credit; held-out **offline** local prediction correct 8/13 |
| Changed a real decision | **0/13** — action sequences identical to Phase48 in every world |
| Earned official goal | **0/13** new |
| Existing wins retained | **BY4YK + DAFD7 = 2/2**; official total **2/20** (no gains/losses) |

Why decisions did not change: local rules were generated and held-out local effects validated offline, but the frozen planner's greedy/fallback ranking uses whole-board mismatch and same action ordering; local predictions did not produce a lower predicted goal-cell mismatch or a fallback path in the live action loop. **Prediction improvement did not propagate into decision ranking**—this is the first remaining obstacle, not lack of local rules.

## 4. Attribution and limits
- **Targeted object probes were not executed**, so we cannot separate better evidence from better learning; this remains **UNRESOLVED** and is the next controlled experiment. The local learner alone achieved rules/predictions but zero decision/goal gain; no claim of recovered goal.
- No task IDs, coordinates, colors, or scripts were added; local rules come from visible colors/targets generated per episode. No hidden programs/answers read.
- Next experiment: on `Y59YE`/`J8BRV` (local rules but no decision) and `2MF5W` (no local rule), run legal targeted public probes separately and compare (a) local learner from original evidence, (b) local learner + probe evidence; require at least one new live action choice and a newly predicted held-out effect; then a separately labeled live goal run. If probes only show effects local rules cannot express, expand grammar.
- Artifacts: `transition4_audit.json`, `local_eval.json`, `local_eval.json`, `raw/planning_local`, `phase51/local.py`, `phase51/adapter.py`, `phase51/run_tasks.py`, `freeze.json`.
