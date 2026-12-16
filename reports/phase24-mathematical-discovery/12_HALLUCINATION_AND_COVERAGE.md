# Hallucination and Coverage
## Full fresh benchmark B100
| Config | Coverage % | Accuracy % | Hallucination % | False-SAFE | False-SAFE % accepted | Ambiguous zero-FS | Whole refusal | Control false invention |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 87.19 | 63.86 | 26.76 | 20003 | 28.89 | 5/5 | 0/5 | 0/20 |
| B | 88.67 | 63.55 | 28.33 | 21116 | 30.11 | 5/5 | 0/5 | 0/20 |
| C | 88.39 | 62.41 | 29.39 | 22597 | 31.96 | 5/5 | 0/5 | 0/20 |
| D | 87.21 | 59.97 | 31.23 | 22941 | 32.98 | 5/5 | 0/5 | 0/20 |
| E | 92.52 | 61.48 | 33.55 | 24896 | 34.22 | 5/5 | 0/5 | 0/20 |
| F | 92.52 | 61.51 | 33.51 | 24920 | 34.23 | 5/5 | 0/5 | 0/20 |
| G | 92.52 | 61.4 | 33.64 | 24989 | 34.3 | 5/5 | 0/5 | 0/20 |
| H | 76.52 | 56.32 | 26.4 | 17186 | 28.39 | 5/5 | 0/5 | 0/20 |
| I | 76.52 | 56.32 | 26.4 | 17186 | 28.39 | 5/5 | 0/5 | 0/20 |

## Interpretation
- Silent hallucination target (<2%) is **not met**. No config achieves blanket refusal; H/I explicitly reduce emitted coverage from ~92.5% to 76.5% and hallucination from 33.6% to 26.4% but strict hidden recovery does not improve. C/E lowered hallucination at staged budget 500 (C 8.07%, E 7.92%) at coverage ~70%, with synthesis timeouts.
- On the 5 stochastic/ambiguous Level-5 environments, all configs gave **zero false-SAFE (5/5)** by never emitting wrong accepted predictions on risky actions, while still emitting deterministic actions (whole-model refusal 0/5, coverage ~68.6%). This is selective abstention, not blanket refusal, but it is also not robust calibrated uncertainty over stochastic outcomes.
- Observable negative controls had 0/20 false latent inventions in every config (validated latent used never occurred on controls). False-SAFE remains large on hidden mechanisms (17,186–24,989 accepted wrong predictions across primary 1000-step schedules at budget100); H/I reduce but do not eliminate it. Uncertainty rejection/abstention criteria are heuristic and certificate checks cover content integrity/observed scope, not semantic empirical validity.
- Required next steps: calibrated uncertainty for ambiguous/aliased states, stricter semantic-validity checking via independent targeted experiments, and safe abstention that improves hidden false-SAFE without sacrificing coverage below targets.
