# 08 — Long-Horizon Failure Analysis

## Strict open-loop performance (no resynchronization; original 36-env benchmark, budget 500)

| Config | Complete @1 | @10 | @20 | @40 | @80 | @100 | @250 | @1000 | Transition acc @80 | @1000 | Final state correct | Silent hallucination | Coverage | False-SAFE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 31/36 | 14 | 6 | 6 | 6 | 6 | 6 | 6 | 59.0% | 54.7% | 50.0% | 36.5% | 86.1% | 7,477 |
| B | 33 | 14 | 6 | 6 | 6 | 6 | 6 | 6 | 61.8% | 58.2% | 52.8% | 35.8% | 90.7% | 7,846 |
| C | 27 | 6 | 5 | 5 | 5 | 5 | 5 | 5 | 49.2% | 46.7% | 41.7% | 26.8% | 63.9% | 6,164 |
| D | 35 | 24 | 24 | 23 | 23 | 23 | 22 | 17 | 78.7% | 78.6% | 77.8% | 14.1% | 91.6% | 3,485 |
| E | 35 | 26 | 26 | 25 | 25 | 24 | 23 | 18 | 81.4% | 81.3% | 80.6% | 12.9% | 93.4% | 3,158 |

E budget-100: complete@10 24, @80 20, @1000 13; A@80 6/A@1000 6. Full horizon tables are in `LONG_HORIZON_RESULTS.md` of Phase21; independent recomputation matches raw.

## Discovery-trajectory gap

For E at budget500, 20 genuine80 discoveries vs 13 strict1000 completions: not "7 identical cases" but 7 cases discovered at 80 that fail by 1000, plus 7 deterministic hidden envs not discovered at80, plus controls/stochastic/observable outcomes. The 7 80-pass/1000-fail cases and their first-error causes:

| Case | First error / cause | Rule responsible | Shortest distinguishing seq |
|---|---|---|---|
| flag_dev_gate | boundary press at cap5 (step ~ after 5 accepted presses) | press pre `h0` missing `v0<5`; latent update correct | pulse,press×6 (7) |
| prev_ho_pair | use effect at larger v0 | observed `use` effect decision-tree overfit; latent prev-action correct | prime,use,prime,use,use,use (6) |
| mode_dev_gate | after counter proxy cycles past visited h | counter_inc_reset pre `h==1||h==4` vs true mode K3 | turn×7,act (8) |
| mode_ho_four | after 6 cycles | counter proxy pre `h>1&&h<=3` vs mode K4 | cycle×6,pulse (7) |
| delay_dev_double | second burst cumulative visible v | delay timer correct; v effect overfit (`v!=0 ->1`) | arm,wait×3,arm,wait×3 (8) |
| delay_ho_burst | second burst cumulative v | same | charge,tick×3,charge,tick×3 (8) |
| mod_ho_accum5 | after accumulated ticks/dumps | counter proxy learned tick condition overfit vs mod5 | dump,tick×5 (6) |

Additional long-horizon exposure: `mod_ho_gate4` passes the 1000-step heldout schedule but its counter proxy (precondition h==2||h==6) differs from true mod4 at `advance×10,unlock` (length11). The evaluation schedule is one random 1000-step path; a different action ordering would fail it. Also `cnt_dev_bonus`, `cnt_ho_phase`, `mode_router` never reach 80-step correct models; `mode_ho_accum` validates wrong proxy but fails h80 (91.25%).

## Component/error decomposition

Measured diagnostic interventions on the same 27 deterministic hidden envs (all oracle assistance clearly labeled):

| Condition | Strict80 complete | Strict1000 complete | What it isolates |
|---|---:|---:|---|
| Frozen Phase21 E automatic (budget500) | 20/27 | 13/27 | Baseline |
| A. Full latent+observable state exposed (no update rule given) | 24/27 | 19/27 | State representation contribution; residual failures = observed-rule synthesis/grammar/trigger |
| B. Correct latent update hypothesis + initial supplied | 24/27 | 19/27 | Update/initialization/composition contribution |
| C. Correct candidate among 12 decoys | 24/27 | 19/27 | Selection/experiment capability given correct candidate |
| E. Expanded effect-synthesis grammar + oracle hypothesis | 25/27 | 20/27 | Grammar contribution (fixes mode_router only) |
| Exact full-state reference model | 27/27 | **27/27** | Execution/runtime ceiling |
| Fixed KeyError wrapper + 8 s cap (diagnostic, no oracle) | 22/27 E / 22/27 D | 15/27 each | Engineering defect contribution |
| 30 s retries on timed-out cases | D recovers prev_repeat and prev_pair@80; not balance/mode_router | pair still fails1000 | Timeout vs logic separation |

Note: exact component-by-component substitution of "perfect initial state" vs "perfect latent initialization" vs "perfect latent update" vs "perfect observable transition" is representation-dependent for wrong-family proxies; we did not fabricate a common representation. What the controlled interventions establish is robust:
- **Perfect latent discovery (state+update) would remove the majority of hidden-state long-horizon failures.** 24–25/27 reach strict80 and 19–20/27 reach strict1000 even with current observed-rule synthesis; exact reference is 27/27.
- **Residual failures unaffected by perfect latent state/update:** counter threshold/bonus/phase observable effects (2), mode clamp effect (1, fixed by expanded grammar), and stochastic refusal (3). So "perfect latent discovery" does **not** remove all remaining failures; independent observed-rule synthesis/grammar and uncertainty/stochastic handling remain.
- **No numerical/execution propagation cause:** exact models and correct constructed models execute 1000/1000; errors are local rule/state/dynamics errors, not accumulated numerical drift. Resynchronizing hidden state is not permitted; error begins at a specific transition and persists.
- **False-SAFE/silent hallucination on failed trajectories:** E budget500 4,328 wrong emitted predictions, 3,158 accepted wrong; 93.1% come from missing latent state, 3.3% stochastic, 1.8% wrong proxies, 1.7% boundary/effect overfit under correct latent, 0.1% control rule. Downstream consequences are not counted separately.
- **Final-state correctness:** E80.6% at1000 vs A50.0%, B52.8%, C41.7%; remaining ~19% gaps align with undiscovered mechanisms/ambiguous controls.

## Answer: how much long-horizon problem would perfect latent discovery eliminate?

Based on controlled diagnostics on the 27 deterministic hidden envs: from E's 13/27 strict1000 (20/27 strict80), perfect latent state/update/initialization moves to ~19–20/27 strict1000 (24–25/27 strict80) — i.e., **roughly 6–7 additional strict1000 environments (~22–26 percentage points of the hidden set) and 4–5 additional strict80 (~15–19 points)**. It does **not** fix the counter/mode effect synthesis issues or stochastic environments, and a strict 90% hidden discovery target would still need a broader/higher-quality solution than current oracle diagnostics. Execution soundness (exact 27/27) shows no hidden runtime failure remains.
