# Hypothesis Search-Space Complexity Audit
## Generator scaling (`audit_search_profile.py`)
| Actions | Phase24 hypotheses | Phase25 hypotheses | Hybrid templates | First guarded_flag_counter index | First counter_pair_coupled index | Mean complexity | Gen time Phase25 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 199 | 220 | 0 | n/a | n/a | 3.00 | 0.0002 s |
| 3 | 540 | 883 | 282 | 600 | 732 | 3.71 | 0.0011 s |
| 4 | 1106 | 2655 | 1428 | 1226 | 2054 | 4.17 | 0.0103 s |
| 5 | 1946 | 6467 | 4320 | late (>2k) | late (>2k) | ~4.5 | 0.0167 s |

All template names unique (no duplicate name waste); growth is ~3.3× per added action, super-linear polynomial in action-label combinations due family template enumeration (especially counter pairs/hybrids/PSR). Hybrid templates are67% of the 5-action library and appear late in default ordering; pool fitting (`_fit_pool_batch`) caps at≤24 candidates and≤3 per family, so most candidates are never fitted. **Correct mechanism can exist in the generated library yet never be attempted**, and deferral/ordering is a major activation bottleneck.

## Observed search effort from raw (Group3 fresh, 100 envs/config)
- A/D baseline: mean616 hypotheses generated (where latent search activated), mean350 search attempts/env; attempt outcomes summed across100 A: 30,329 inconsistent,352 fit_failed,643 consistent_candidate,3,090 consistent_deferred,300 eliminated_by_evidence,51 eliminated_by_validation,54 validated. E hybrid: mean1125 generated/env,640 attempts/env; 52,860 inconsistent,751 fit_failed,1,053 consistent_candidate,8,748 consistent_deferred,416 evidence-eliminated,60 validation-eliminated,72 validated.
- Top attempted families A: mode_cycle7805, timer_cycle5292, counter_up_down_cap4500, counter_inc_cap_reset4470, delay_timer2433, flag_counter2329, two_flags1566. E replaces top with counter_pair_coupled12,584 and guarded_flag_counter8,918 — massive search burden on hybrid families while results barely improve.
- Average generated candidates can be616–1125 per env and still miss the true family or validate a wrong proxy; massive redundant template evaluation (inconsistent candidates dominate >95% of attempts). No caching of failed parameterizations/structural equivalences across envs; fractional reuse only via memory family support (Phase25 direct math, no success gain).

## Wasted computation and limits
- **Dominant CPU cost is not hypothesis generation itself** (gen times milliseconds) but fitting/validating and visible rule synthesis in `phase17/learner.py:synthesize_expression→_fit_tree→_eval_term`; profile on fresh math environment D: ~98% of 1.28s constructive time in `_refit_dirty_actions→_fit_action_visible→synthesize_expression`; timeout stacks in `expr.py`/`learner.py` closures.
- Timeouts at budget100 fresh: 10/25 math_affine2 and3–4/5 irregular across configs; extra computation timeout20 on failed envs changed no metric (21.6% mean accuracy identical). Adding more brute-force search is not the efficient direction; structural pruning/grammar/algorithmic fitting needed.
- **Largest source of wasted computation:** enumerating huge overlapping template variants (mode/counter/hybrids) and repeatedly running deep expression-tree synthesis on ordinary observations/refits, while candidate pool cap/deferral prevents systematic exploration of distinct families. Additional expressiveness (Phase25 hybrids) made library3× larger at4 actions and worsened timeouts/hallucination without proportional gains.
