# Fresh Sealed Phase26 Benchmark
## Actual sample and design
Target100 not met due time/budget; actual **30 new-seed instances** created in `phase26/sealed26.py` (10 mechanism kinds ×3 seeds/params, new IDs/seeds not used in Phase25 implementation; derived from independent audit mechanism handlers: math_control, hidden_counter, timer_hybrid, coupled_counters, permissions, fsm_outside_grammar, queue_timer, transactional_control, stochastic_ambiguous, outside_nonlinear). Manifest/frozen seeds saved; learner receives black-box interface only; no ground truth passed. This is fewer than100 and overlaps audit mechanism concepts; report actual size.
## Method
For each env built frozen Phase25 D candidate population (budget100 timeout2.5) capturing symbolic/spatial models; then fixed-candidate selectors A/B/C/F/I/J at budgets0/25/100; evaluation independent schedules. 3/30 environments timed out/no candidates; 23/27 candidate-bearing envs have1 candidate, only4 have2 candidates; only1 env has candidates with different complete80 outcomes. Oracle complete80=7/30, complete1000=5/30.
## Results (full table raw/fresh_selection_results.json)
| Method | Budget | Selected | Complete80/30 | Complete1000/30 | False sel | Correct abst | Unnecessary abst | Actions total |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A_original | 0 | 27 | 7/30 | 4/30 | 0 | 0 | 0 | 0 |
| B_random | 0 | 27 | 7/30 | 4/30 | 0 | 0 | 0 | 0 |
| C_simplest | 0 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 0 |
| F_pairwise | 0 | 26 | 6/30 | 4/30 | 0 | 0 | 1 | 0 |
| I_aami | 0 | 26 | 6/30 | 4/30 | 0 | 0 | 1 | 0 |
| J_oracle | 0 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 0 |
| A_original | 25 | 27 | 7/30 | 4/30 | 0 | 0 | 0 | 0 |
| B_random | 25 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 0 |
| C_simplest | 25 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 0 |
| F_pairwise | 25 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 4 |
| I_aami | 25 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 4 |
| J_oracle | 25 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 0 |
| A_original | 100 | 27 | 7/30 | 4/30 | 0 | 0 | 0 | 0 |
| B_random | 100 | 27 | 7/30 | 4/30 | 0 | 0 | 0 | 0 |
| C_simplest | 100 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 0 |
| F_pairwise | 100 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 4 |
| I_aami | 100 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 4 |
| J_oracle | 100 | 27 | 7/30 | 5/30 | 0 | 0 | 0 | 0 |

- A original/simplest/random/active/oracle all get7/30 complete80 (oracle ceiling); AAMI at budget25 recovers7 with0.15 mean actions; budget0 loses1 due abstention. No selection method can raise complete80 because 26/27 candidate-bearing scenarios either have only one model or candidates agree; for `p26_audit_counter_threshold_0` both candidates fail80 anyway; on `transactional_0` both candidates complete80 but differ complete1000; across the30 instances complete1000 is C/simplest5, A4, F/I5, oracle5. Candidate generation/search is the bottleneck, not selection.
- Long horizon: selected complete1000 4–5/30; hidden strict genuine not computed/eligible for most controls; target fresh hidden strict1000 30% impossible with observed candidate populations. Hallucination/coverage selected models not separately re-scored per-prediction here; primary strict eval uses exact open-loop; failed selected models remain high error.
- Independent selection metrics confirm no evidence of AAMI improvement on fresh environments; candidate coverage must be addressed by rival/reconstruction/generation research.
