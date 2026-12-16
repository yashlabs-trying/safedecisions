# Long-Horizon Fidelity
## Protocol
Primary evaluation is strict open-loop after construction: model starts from its own initial full state (observed + learned latent initial values), runs a 1000-step independent held-out schedule, receives no ground-truth state injection, no resynchronization, no hidden access and no evaluation-time learning. UNKNOWN/abstention is not counted as exact completion. A secondary multischedule check runs three independent 250-step schedules (40/80/250 complete) for mechanism-recovery classification. Corrected/event/periodic simulation modes were **not implemented** in frozen Phase24 code (only strict mode evaluated).

## Full fresh benchmark B100 horizon completeness (number of complete trajectories; denominator 100)
| Config | 10 | 20 | 40 | 80 | 100 | 250 | 500 | 1000 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 60 | 47 | 38 | 35 | 33 | 25 | 21 | 21 |
| B | 65 | 53 | 41 | 38 | 36 | 28 | 22 | 22 |
| C | 61 | 44 | 38 | 34 | 32 | 24 | 20 | 20 |
| D | 58 | 43 | 36 | 30 | 28 | 19 | 16 | 16 |
| E | 64 | 51 | 39 | 31 | 29 | 20 | 16 | 16 |
| F | 64 | 51 | 40 | 32 | 30 | 21 | 17 | 16 |
| G | 64 | 51 | 40 | 32 | 30 | 21 | 17 | 16 |
| H | 56 | 46 | 38 | 32 | 30 | 21 | 17 | 16 |
| I | 56 | 46 | 38 | 32 | 30 | 21 | 17 | 16 |

Hidden-scope genuine strict1000: A 6/75, B 7/75, C 5/75, D 1/75, E–I 1/75. Complete1000 across all 100 includes controls/ambiguous and proxy completions (A 21, B 22, C 20, D/E/F/G/H/I 16); complete trajectories are never counted as hidden mechanism recovery unless validated latent variables are used and complete80 holds.

## First failure / false-safe behavior
Most noncomplete trajectories fail early (first emitted error typically in the first tens of steps) because hidden state was not discovered or a wrong proxy was admitted. False-SAFE counts remain high (17k–25k accepted wrong predictions per configuration across primary schedules at B100); H/I uncertainty lowers emitted coverage and hallucination but does not fix accepted wrong actions. Error detection latency/recovery in correction mode is **not measured** (no correction mode implemented); multischedule mechanism recovery counts (4–5 for A/B) show some single-schedule completions are schedule-specific proxies. Long-horizon fidelity targets (75% strict80, 60% strict1000 on hidden) are far from met.
