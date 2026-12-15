# Failure Traces and Selected Success Traces

Machine-readable extracts are in `traces/`; complete records are in `raw/phase20_results.json`. All trace numbers are from the frozen run `9733750`.

## 1. `craft_holdout_budget100.json` — interacting rules, held-out, budget 100

Environment `p20_int_ho_craft`: `gather_wood`, `gather_stone`, `craft_tool` (requires wood≥2 & stone≥1; subtracts wood−2, stone−1, sets tool=true), `build` (requires tool & !house & wood≥1; house=true).

| Config | Success | Held-out acc | Hallucination | Contradictions | Final rule issue |
|---|---:|---:|---:|---:|---|
| A | 0 | 57.5% | 42.5% | 0 | `craft_tool` precondition `(v0+v1)>5` (wrong threshold); `build` precondition `v2` (ignores wood/house) |
| B | 0 | 21.9% | 78.1% | 4 | `craft_tool` improved to `(v0>1)&&(v1!=0)` but `build` became `false` and reward became `0`; all rules `SURVIVED` |
| C | 0 | 21.9% | 78.1% | 2 | Same `build=false`/reward 0 as B |
| D | 0 | 23.1% | 76.9% | 0 | `craft_tool` and `build` both `false`, reward 0; no contradictions during stress probes |

- B's first contradiction: state `[2,1,false,false]`, action `craft_tool`, predicted rejected, observed accepted to `[0,0,true,false]`. B then recorded three more similar boundary contradictions for `craft_tool`.
- Final B rules all fit the observed evidence (all `SURVIVED`) but fail held-out evaluation at step 9 on `craft_tool` (state mismatch), and `build` has no positive accepted evidence after the probe redistribution so synthesis picks the constant-false rule. `SURVIVED` means "fit finite evidence", not "correct on unvisited states".
- This is the clearest negative result for B/C/D: counterexample probes alone can rebalance evidence toward negative boundary cases and starve positive compositions; there is no model-version comparison/rollback or positive-coverage requirement.

## 2. `produce_dev_budget50.json` — interacting rules, dev, budget 50

Environment `p20_int_dev_produce`: `charge`, `power`, `mine`, `smelt`; `smelt` should decrement ore (`v1`) and increment ingot (`v2`).

- A: success, held-out 100%; learned `smelt` precondition `v1 != 0`, effects `v1-1`, `v2+1`; reward `v2>=2`.
- B/C/D: fail with held-out accuracy 13.75–15.6%, hallucination 84–86%; contradictions on `mine`/`smelt`; B learned `smelt` effects `v1=0, v2=1` (wrong constant overwrite) and reward `0`; all action rules still `SURVIVED` because they fit observed evidence.
- First held-out error: step 9 (`mine` acceptance/state) for C/D, step 12 (`smelt` state/reward) for B. Shows non-monotonic synthesis: extra real probes changed a previously correct baseline rule; falsification detected some rule mismatches but the final re-synthesis chose a spurious simpler rule and no gate caught it.

## 3. `familiar_grid_holdout_budget100.json` — whole-env D loses a held-out success

Environment `p20_fam_ho_grid`: `inc_x`/`inc_y` capped 5, `flip`, `zero`; reward is 1 iff `x>=3 and y>=3`.

- A/B/C: action rules exact and reward `(if v1<=2 then 0 else (if v0<=2 then 0 else 1))`; held-out 100%, success.
- D: action rules identical/exact, but reward became `(if (v0+v1)<=5 then 0 else 1)`; held-out 93.75%, reward mismatch at step 42, hallucination 6.25%, success false. D recorded 0 contradictions during its stage, so no contradiction/gating signal fired.
- This is a reward-model failure, not an action-rule failure. The gate only rejects action rules and unresolved synthesis; it does not validate reward/termination expressions unless synthesis fails outright.

## 4. `hidden_parity_holdout_budget100.json` — detecting insufficiency, not latent state

Environment `p20_hid_ho_parity`: visible score only; hidden parity boolean toggles on `gain`, gates `bonus` (+2), reset clears.

| Config | Success | Acc | Coverage | Hallucination | Contradictions | Rule status |
|---|---:|---:|---:|---:|---:|---|
| A | 0 | 0.0% | 0.0% | n/a | 0 | prior model UNKNOWN; all refusal |
| B | 0 | 66.9% | 66.9% | 0.0% | 11 | `bonus` INSUFFICIENT; `gain`,`reset` SURVIVED |
| C | 0 | 66.9% | 66.9% | 0.0% | 5 | same as B |
| D | 0 | 66.9% | 66.9% | 0.0% | 7 | same as B |

- Learned syntax is unchanged (`bonus` pre true, +2), but contradictions on repeated visible contexts cause B/C/D to gate `bonus` off. This improves apparent accuracy and removes blanket refusal vs A while hiding no true hidden-state construction: no hidden variable is created and construction success stays 0. The 66.9% held-out number is mostly the two non-gated actions matching; it is not hidden mechanism discovery.

## 5. `hidden_delay_holdout_budget100.json` — coverage drop from gating

Environment `p20_hid_ho_delay`: visible signal; hidden pending/timer; `send` starts delayed signal, `tick` decrements hidden timer, signal becomes 1 after 2 ticks.

| Config | Acc | Coverage | Hallucination | Contradictions | Status |
|---|---:|---:|---:|---:|---|
| A | 68.1% | 100.0% | 31.9% | 0 | all rules SURVIVED; wrong hidden effects |
| B | 51.2% | 70.6% | 27.4% | 1 | `send` INSUFFICIENT; `tick`,`clear` SURVIVED |
| C | 33.1% | 37.5% | 11.7% | 9 | `send`,`tick` INSUFFICIENT; only `clear` SURVIVED |
| D | 33.1% | 37.5% | 11.7% | 22 | same as C |

Cross-rule/whole-env probes surface hidden timer contradictions (C 9, D 22) but only remove predictions; the remaining model still has no timer state. Hallucination falls, but held-out accuracy and useful coverage fall more, and hidden construction remains 0. This shows why "reject more" is not a solution to missing latent state.

## 6. `threshold_holdout_budget25.json` — positive sparse-budget falsification trace

Environment `p20_unf_ho_threshold`: threshold alarm/drop/ack/reset. At budget 25:

- A: success false, held-out 95.6%, hallucination 4.4%; `drop` precondition true, effect `if (v1||v2) then 2 else 0` (wrong); first error step 34 on `drop` state.
- B: success true, held-out 100%, hallucination 0; 3 contradictions on `ack`/`bump`/`drop`; learned `drop` effect `(if (v0<=1) then 0 else v0-1)` and `reset` effect `v0=0`; all action rules SURVIVED; no held-out error.
- C/D: same success/accuracy/contradictions as B.

This is the positive mechanism: targeted boundary probes found concrete counterexamples with only 25 real actions and the re-synthesized rules generalized to held-out trajectories. The same falsification machinery also produced the `craft`/`produce` regressions when extra probes skewed evidence or changed reward synthesis.
