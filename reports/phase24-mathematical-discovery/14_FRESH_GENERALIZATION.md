# Fresh Generalization on the Sealed Phase24 Benchmark
## Benchmark coverage and fairness
100 environments = 20 mechanism kinds ×5 variants, frozen before final runs; role names verified against handlers; hidden state strictly fewer observed coordinates than full state; controls observe full state; stochastic Level5 environments are the only ambiguous scope. No ground-truth-hidden leakage; learner sees only action labels, observed state/acceptance/outcome. Sample target of 100 environments was met in count; however suggested real-system environments are only partially represented (permission and queue/retry abstractions included; SQLite/Git/filesystem/transactions APIs are **not** implemented—a scope gap).

Level distribution: L1 20, L2 25, L3 30, L4 20, L5 5. Splits: dev 60 (45 hidden), holdout 40 (30 hidden).

## Full fresh results at budget 100
| Config | Hidden discovery ≥80 | Strict1000 genuine | Construction success | Complete1000 (all) | Accuracy % | Coverage % | Silent hallucination % | False-SAFE | Timeouts/errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 9/75 (12%) | 6/75 (8%) | 35/100 | 21/100 | 63.86 | 87.19 | 26.76 | 20003 | 0/0 |
| B | 12/75 (16%) | 7/75 (9.3%) | 38/100 | 22/100 | 63.55 | 88.67 | 28.33 | 21116 | 0/0 |
| C | 8/75 (10.7%) | 5/75 (6.7%) | 34/100 | 20/100 | 62.41 | 88.39 | 29.39 | 22597 | 0/0 |
| D | 4/75 (5.3%) | 1/75 (1.3%) | 30/100 | 16/100 | 59.97 | 87.21 | 31.23 | 22941 | 0/0 |
| E | 5/75 (6.7%) | 1/75 (1.3%) | 31/100 | 16/100 | 61.48 | 92.52 | 33.55 | 24896 | 0/0 |
| F | 6/75 (8%) | 1/75 (1.3%) | 32/100 | 16/100 | 61.51 | 92.52 | 33.51 | 24920 | 0/0 |
| G | 6/75 (8%) | 1/75 (1.3%) | 32/100 | 16/100 | 61.4 | 92.52 | 33.64 | 24989 | 0/0 |
| H | 6/75 (8%) | 1/75 (1.3%) | 32/100 | 16/100 | 56.32 | 76.52 | 26.4 | 17186 | 0/0 |
| I | 6/75 (8%) | 1/75 (1.3%) | 32/100 | 16/100 | 56.32 | 76.52 | 26.4 | 17186 | 0/0 |

## By difficulty level (hidden discovery ≥80 / hidden-scope count)
| Level | A | B | C | D | E | F | G | H | I |
|---:|---|---|---|---|---|---|---|---|---|
| 1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| 2 | 1/25 | 2/25 | 1/25 | 2/25 | 4/25 | 4/25 | 4/25 | 4/25 | 4/25 |
| 3 | 5/30 | 7/30 | 6/30 | 1/30 | 1/30 | 2/30 | 2/30 | 2/30 | 2/30 |
| 4 | 3/20 | 3/20 | 1/20 | 1/20 | 0/20 | 0/20 | 0/20 | 0/20 | 0/20 |
| 5 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |

- Level1 observable controls: 17/20 construction for every config (obs_resource 5/5, obs_threshold 5/5, obs_counter 4/5, obs_delay_visible 3/5); no hidden-state requirement. Level2: E/G reach 4/25 hidden; B 2/25. Level3: B 7/30 best, A 5/30, C 6/30. Level4: A/B 3/20 (only state_alias variants; coupled counters, permissions, hidden FSM fail) and E–I 0/20 hidden. Level5 stochastic: 0/5 hidden strict; zero false-SAFE 5/5 but whole-model refusal 0/5.
- Splits (dev/holdout hidden discovery): A 6/45 dev, 3/30 holdout; B 7/45 dev, 5/30 holdout; C 6/45, 2/30; E 4/45, 1/30; G/I 4/45, 2/30. B generalizes best but still only 16.7% of hidden holdout envs (5/30), far below target.
- Per-kind best B: counter_gate 3/5, state_alias 3/5, mod 2/5, countdown 1/5, delayed_pulse 1/5, composed_cf 1/5, rare_threshold 1/5; zero on counter_bonus, flag_counter, FSM, permissions, coupled counters, queue/retry, two_indep, misleading_offset. Accuracy/hallucination can look good on failed discovery (e.g. misleading_offset ~97% accuracy/2.7% hall at B100 despite no genuine hidden discovery) — reinforcing the need to report mechanism recovery separately from prediction scores.
- Staged budget curves (20-env v0 subset, all configs; full records in `raw/sealed24_staged_v0.json`): B is strongest at 250 (6/15 hidden, 10/20 construction, 65.4% acc, 16.5% hall, 1 timeout) and 500 (7/15, 11/20, 66.0%, 15.7%, 1 timeout); E/F/G match B at 100 (3/15 hidden, 8/20 construction) but not at 500; C improves hallucination to 8.07% at 500 but has 3 timeouts and 6/15 hidden; H/I always reduce coverage to ~58–78% with no strict gain.

## Target status
Fresh hidden-state discovery target 70% min / 90% stretch: observed 16.0% best (fail). Unfamiliar construction 75%/90%: 38% best (fail). Strict80 75%: hidden-scope 16% / overall construction 38% (fail). Strict1000 60%: 9.3% hidden (fail). Silent hallucination <2%: best 26.8% at full B100 (fail; staged C 8.07% still fail). Useful coverage ≥85%: A/B/C/E/F/G pass full B100 (85–92.5%), H/I 76.5% fail. Correct hypothesis generation 85%: template-attempt proxy at most 29/75 (39%) (fail). Crashes 0: 0 errors/timeouts main B100; staged high-budget timeouts 1–6 (fail under timeout-as-failure). Observation reduction 2×: not demonstrated. False SAFE on tested cases 0: hidden false-SAFE counts 17k–25k (fail overall), though ambiguous zero-FS 5/5.
