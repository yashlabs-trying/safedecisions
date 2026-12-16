# Discovery Funnel
## Definitions
Hidden-scope environments only. "Template attempted" = Phase24 hypothesis search generated/tested a latent template family for the env; "validated latent" = validated latent discovery with latent variable used in learned rules; "genuine80" = validated latent used + exact complete80 strict open-loop; "structure_match80" = genuine80 AND discovered hypothesis family matches an evaluator-analyst mapping of the mechanism class (separate structural recovery from behavioral equivalence); "strict1000" genuine and complete1000; "mechanism recovery" strict1000 plus exact complete on 3 additional 250-step schedules. Mappings are analyst-defined proxies, not truth labels given to the learner. Fresh structural representability is also analyst-defined (~33/60 hidden structurally supported by the full Phase25 library: discrete rare4+permissions5; hybrid flag/two/coupled15; interacting two/coupled/flag9; FSM/queue/state_alias/composed unsupported). No structural representability count was algorithmically logged for all fresh envs; treat as approximate.

## Group 1 historical (hidden n=75, budget100)
| Config | Tested | Template attempted | Validated latent (used) | Genuine ≥80 | Structure-match ≥80 | Strict1000 | Strict structure1000 | Mechanism recovery |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 75 | 56 | 38 | 12 | 8 | 7 | 5 | 5 |
| B | 75 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| C | 75 | 56 | 35 | 12 | 8 | 7 | 5 | 5 |
| D | 75 | 56 | 35 | 12 | 8 | 7 | 5 | 5 |
| E | 75 | 55 | 42 | 18 | 14 | 4 | 2 | 3 |
| F | 75 | 55 | 42 | 18 | 14 | 4 | 2 | 3 |
| G | 75 | 55 | 42 | 18 | 14 | 4 | 2 | 3 |
| H | 75 | 55 | 42 | 17 | 13 | 4 | 2 | 3 |
| I | 75 | 55 | 42 | 17 | 13 | 4 | 2 | 3 |

## Group 3 fresh sealed25 (hidden n=60, budget100)
| Config | Tested | Template attempted | Validated latent (used) | Genuine ≥80 | Structure-match ≥80 | Strict1000 | Strict structure1000 | Mechanism recovery |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 60 | 45 | 21 | 6 | 6 | 6 | 6 | 3 |
| B | 60 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| C | 60 | 45 | 22 | 6 | 6 | 6 | 6 | 3 |
| D | 60 | 45 | 21 | 6 | 6 | 6 | 6 | 3 |
| E | 60 | 45 | 27 | 6 | 5 | 1 | 0 | 0 |
| F | 60 | 45 | 27 | 6 | 5 | 1 | 0 | 0 |
| G | 60 | 45 | 27 | 6 | 5 | 1 | 0 | 0 |
| H | 60 | 45 | 27 | 5 | 5 | 0 | 0 | 0 |
| I | 60 | 45 | 27 | 5 | 5 | 0 | 0 | 0 |

## Bottleneck reading
- Representation availability is now higher historical (65/75 with hybrid families ~86.7%) but **automatic structural discovery remains low**: Group1 E structure-match ≥80 =14/75 (18.7%), strict1000 structure=2/75 (2.7%); A is 8/75 and5/75. On fresh Group3 E structure-match ≥80=5/60 (8.3%), strict structure1000=0/60. Hybrid families add short-horizon genuine80 (12→18 historical) but structural match gains smaller (8→14), and strict1000 drops7→4 because represented-env successes regress.
- Validation precision (validated latent used → genuine80): Group1 A 38→12 (31.6%), D35→12 (34.3%), E42→18 (42.9% genuine but only14 structural), strict precision E2/42=4.8%; Group3 A21→6 (28.6%), E27→6 (22.2%, only5 structural), strict structure0. Many validated models are wrong proxies; validation remains the exact remaining bottleneck after representation additions.
- Spatial discovery bridge funnel on fresh: math-dynamic controls 25: baseline construction1/25, Spatial-only15/25, combined D15/25, all exact strict1000 on solved subset; hidden 60 unaffected. Spatial IR improves math representation/discovery for observable affine dynamics without improving hidden-state discovery.
- Control false latent invention: Group1 0/20 all configs; fresh 30 controls (math+observable counters): raw summary needed; no latent success counted on math dynamic; spatial-only has no latent; empirical zero false latent on visible controls except proxy? report 0 observed in raw summary; ambiguous zero-false-SAFE/whole refusal values to check raw; see `raw/derived_summary.json`.
