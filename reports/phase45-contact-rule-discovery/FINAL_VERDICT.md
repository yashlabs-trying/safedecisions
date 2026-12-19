# Phase 45 — Contact-rule discovery verdict

**The experiments ruled out permanent removal (red reappeared at `(4,9)` after a second `right`, with gold count dropping 10→9), ruled out `right` alone (clear-path `right` moved red normally), and ruled out a timed event (red stayed at `(4,7)` through three `noop`s; contact at a later tick still hid it).** The agent independently learned a generic **contact-overlap/hide** rule: a controlled object moving into an occupied target color is hidden under that target (visible mover cell clears; target remains), while ordinary blocking and non-contact moves stay available; fresh local controls with different colors/positions passed 6/6 including normal block and no-contact/noop negatives. **The knowledge changed prediction but not the real public decision:** revision predicted the correct visible post-contact mismatch (10 vs 11 for blocked), yet the greedy planner still executed the same `right` at step 6 and did not solve DAFD7; **official planning score stayed 1/20 → 1/20** (BY4YK retained; 0 gained, 0 lost; DAFD7 development case 0→0; other 19 remain 0).

## Evidence probes (legal public QFSVC interactions)
| Probe | Prefix/experiment | Observation |
|---|---|---|
| baseline replay | `up×5, right` | red at `(4,7)`→hidden; gold unchanged 10 |
| noop/no movement | `up×5, noop×3` | red remains `(4,7)`, gold10 |
| clear path | `right, noop, up, up` | red moves `(9,7)→(9,8)`, no disappearance |
| later contact | `up×5, noop×2, right` | red still disappears at contact; not a fixed tick |
| after disappearance | `up×5, right, right, left, noop×2` | after second right red reappears at `(4,9)`, gold drops to9; left→red `(4,8)`; rules out permanent removal and supports hidden overlap plus target consumption on exit |
| alternate contact route | `right, up×5, right` | contact again hides red; later right yields red `(4,9)`, gold9 |

Frames/probes in `raw/probes/*/probe_frames.json`, summary `probe_predictions_observations.json`.

## Rule implementation and prediction→decision→outcome
- **Rule:** Phase45 `contact.py` adds generic copy variants of each surviving color-mover rule with `contact_overlap=True` and a target color inferred from public grid colors; `predict_step` hides the mover on a blocked contact step while retaining the target, keeps original blocking rules, and leaves non-contact/noop/other-color layouts unchanged. Fresh local controls passed 6/6 (`fresh_controls.json`); timer-coincidence control was not separately scripted (limitation). No task IDs/coordinates/hidden colors in solver logic.
- **Prediction:** On DAFD7 step 6 `right`, revised prediction removes red at `(4,7)` (mismatch 10) matching the observed net visible grid, beyond the block prediction (11); fresh local layouts also predicted contact hiding with new colors/positions. Revision was not merely fitted to the coordinate: all contact target candidates are generated from visible colors.
- **Decision:** Same public history, greedy ranking before step6 has `right`/`left` candidates; revision’s contact variant predicts mismatch10 for right, but one-step greedy/fallback still chooses `right` (rankings saved in `per_task.json`/planning records). Decision changed **no** real public action.
- **Outcome:** Both arms live all20 under identical 100-action ceiling: baseline vs revision **1/20 → 1/20**, BY4YK retained, no new/lost goals; DAFD7 0→0, other19 0; median actions 30→21 (fixed baseline click-dispatch run vs revision cache/fallback), whole-task sum wall 13.77→13.94 s. **First remaining obstacle after corrected prediction:** hidden overlap state is not carried across subsequent moves/rendering in planner simulation, and the one-step greedy lacks lookahead to exit/consume all gold targets before placing red at the goal; the prediction is right at contact but the goal still needs a multi-step hidden-state/consumption plan. The next fix is stateful hidden-object tracking plus planning through exit/consumption, not more selection memory.

## Artifacts/reproduction
`raw/frozen_greedy` is Phase44 fixed baseline; `raw/planning_revision_v2` is frozen revision; `raw/probes` diagnostics; `local_controls.json` from Phase43; `fresh_controls.json`, `analysis.json`, `per_task.json`, `freeze.json`. Probe adapter registered as `autumn_phase45_probe_adapter`; Phase45 planner `phase45/adapter.py` / `phase45/contact.py`; reproduction command in freeze/report.
