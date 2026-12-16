# Data vs Algorithm Experiment
## Controlled comparisons available from audit experiments
| Intervention | Baseline | Diagnostic result | Gain | Interpretation |
|---|---|---|---|---|
| A Existing algorithm baseline D/B100 (6 failed fresh envs) | mean acc21.6%, complete80 1/6 | — | — | — |
| B More observations (+400 actions; D/B500) | acc21.6%, complete80 1/6 | acc38.2%, complete80 2/6, strict1/6 | +16.6pp acc, +1 strict | Evidence quantity matters for some permissions/flag/two-indep; not enough for FSM/queue/coupled |
| C More computation (timeout20 vs2.5; same data) | acc21.6%, complete80 1/6 | identical | 0 | More search wall time alone no benefit; timeouts are algorithmic complexity, not simply budget-starved |
| D Better-selected observations (oracle experiment sequence) | Phase24 oracle C/E acc37.6/46.7 vs base47.5 on10 failed envs | no robust gain | negative | Current role-guided sequence didn't help; Phase25 selector also no gain vs baseline (D vs A), while identifiability shows1–4 action suffixes exist—selection target is wrong |
| E Richer grammar/hybrid E on full-state oracle | full-state D acc71.7% | full-state E acc71.7% | 0 | Grammar added on top of full state gives no gain on sample; on non-full-state historical E gained80-step hidden +6 but lost strict1000/raised hall—mixed |
| F Correct structural hypotheses / full-state exposure | base21.6% | full-state D71.7%, complete80 2/6 | +50.1pp | Representation/hypothesis class is largest tested lever; coupled remains41.7% → update synthesis still missing |
| G Correct model selection (dual-subset oracle) | symbolic complete80 6/21 | best-of symbolic/spatial oracle complete80 20/21 | +14/21 | Model selection/validation is huge potential; current verifier picks wrong model in71–96% validated cases |
| H Manually supplied correct reusable mechanism (math adapter) | cold affine15/15 | manual-correct15/15 | 0 success; prior used15 | Cold data/algo already solve; memory cannot add success on easy tasks |
| I Engine-level curriculum identical alg with memory opportunities | flat7/20 checkpoints | flat7/20,0 writes due58/100 timeouts | 0 | Algorithm/hook timing/timeout prevents memory, not lack of data |

## Learning curves / saturation
- Phase25 fresh A/D construction as budget rises (staged10-env subset): B/D solve math controls from25 actions; hidden discovery stays0–2/10 from25 to1000 and timeouts rise at250+; no continued improvement with more data for hidden mechanisms. Historical Phase24/25 budgets showed modest increases from25→500 on subset (B hidden1→7/15) but with timeouts; full100 budget100 already near saturation for current search/validation. Additional observations cannot help if wrong proxy fits finite observations/never sees collision history; oracle extra data solves only1/6.
- Rich **informative** data hypothesis: identifiability audit shows2–6 targeted observations from a collision history suffice theoretically for14/14 sampled mechanisms; current 100-action unguided schedules do not cover the right collision/suffix. Small informative datasets should beat large uninformative ones; current system does not select them.
- **Dominant limitation:** algorithm/representation/validation, not raw data quantity or compute: full-state oracle +50pp, model-selection oracle +14/21, identifiability requires≤6 obs vs100, more compute0, extra data +16.6pp on only some. Rank: verification/model selection + hidden-state representation/update synthesis > targeted experiment selection > data quantity > compute.
