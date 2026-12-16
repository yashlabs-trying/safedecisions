# Predictive Latent-State Discovery (Architecture A / Config B)
## Implemented mechanism
`predictive_state_hypotheses` in `phase24/hypotheses24.py` constructs generic history-based latent features from the action interface: accepted-action count features (caps 2/3/4), time-since-action ages (caps 3/5), last-action one-hot/code indicators and extra counter/timer families (monotone counter, capped monotone counter, cyclic timer, two-reset counter). Candidate updates are action-conditioned recurrences; fitting/validation only sees observed transitions. No hidden-state count/type/initial/mechanism family is supplied to the learner. Proactive root probes and continuous verification from Phase23 D seek histories with identical observations that lead to different future behavior before an accidental contradiction.

## Results (full fresh 100, budget 100)
| Config | Hidden discovery ≥80 | Strict1000 | Construction | Accuracy % | Coverage % | Hallucination % | False-SAFE |
|---|---:|---:|---:|---:|---:|---:|---:|
| A baseline | 9/75 (12.0%) | 6/75 | 35/100 | 63.86 | 87.19 | 26.76 | 20,003 |
| B + PSR | 12/75 (16.0%) | 7/75 | 38/100 | 63.55 | 88.67 | 28.33 | 21,116 |

B improves hidden discovery by +3 environments and construction by +3 over A; multischedule mechanism recovery improves 4→5; controls had 0/20 false latent inventions. Staged 20-env budget curve: B is best or tied at 250 (6/15 hidden, 10/20 construction) and 500 (7/15, 11/20), with 1 timeout at 250/500 (higher budgets hit synthesis/fitting complexity for some PSR candidates). Per-kind B successes include counter_gate 3/5, state_alias 3/5, mod 2/5, countdown/delayed/composed 1/5 each; B did not solve flag_counter, permissions, FSM, coupled counters, queue or two-counter environments. PSR explicitly invented latent variables that were used in learned rules in 38 hidden envs, but only 12/38 reached genuine complete80, showing representation availability does not ensure correct identification/validation.

## Limits
No state-splitting/merging over Nerode equivalence classes, no general hidden FSM induction (multi-action transition tables), no multiple coupled hidden counters, no delayed queue/resource combinations and no stochastic latent model. PSR hypotheses are bounded finite feature sets with fixed update laws, not an automatic latent representation learner; incorrect proxies can still be validated on finite fresh sequences. Conclusion: predictive-history features give a small real gain but are far below the 70% hidden-discovery target; representation generality is a primary bottleneck.
