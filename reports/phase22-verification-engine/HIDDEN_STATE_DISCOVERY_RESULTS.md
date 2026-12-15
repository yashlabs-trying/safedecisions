# Hidden-State Discovery Results

## Budget curves by suite (hidden non-ambiguous denominator)

### Historical regression (27 hidden; budgets 20/50/100/250/500 genuine80)

| Config | 20 | 50 | 100 | 250 | 500 | Strict1000 @500 |
|---|---:|---:|---:|---:|---:|---:|
| A frozen Phase21 | 3 | 10 | 15 | 16 | 18 | 12 |
| B bug fix | 3 | 14 | 17 | 18 | 21 | 15 |
| C + state/rule/relationship | 3 | 13 | 16 | 20 | 20 | 19 |
| D + adaptive | 3 | 13 | 16 | 21 | 21 | **21** |
| E + uncertainty/cert | 3 | 13 | 16 | 21 | 21 | **21** |
| F + invariant/monitor | 3 | 13 | 16 | 21 | 21 | **21** |

### Sealed regression (24 hidden in this harness)

| Config | 20 | 50 | 100 | 250 | 500 | Strict1000@500 |
|---|---:|---:|---:|---:|---:|---:|
| A | 1 | 2 | 6 | 8 | 9 | 6 |
| B | 2 | 2 | 9 | 11 | **12** | 9 |
| C | 2 | 4 | 6 | 9 | 9 | 8 |
| D | 2 | 4 | 5 | 11 | 11 | 9 |
| E/F | 1 | 4 | 5 | 11 | 11 | 9 |

### Fresh qualification (26 hidden; 15/15 split)

| Config | 20 | 50 | 100 | 250 | 500 | Held-out@500 | Strict1000@500 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 2 | 9 | 11 | 11 | 12 | 6/13 | 9 |
| B | 3 | 10 | 14 | 14 | **14 (53.8%)** | **7/13** | 12 |
| C | 3 | 8 | 9 | 12 | 11 | 4/13 | 11 |
| D | 3 | 8 | 9 | 12 | 12 | 4/13 | 12 |
| E | 2 | 8 | 9 | 12 | 12 | 4/13 | 12 |
| F | 2 | 8 | 9 | 12 | 12 | 4/13 | 12 |

Fresh held-out construction: B 7/15 (46.7%), A 6/15 (40%), C/D/E/F 4/15 (26.7%) at budget500. No latent invention on fresh negative controls (0/2 per config at budget500; 0 across all budgets? see raw).

## What improved

- **Engineering fix (A→B):** +3 historical hidden, +3 sealed, +2 fresh at budget500; KeyErrors 12/27/14→0; accuracy/hallucination substantial gains. This is the largest and most robust gain.
- **Verification (C/D/E/F) on historical:** strict1000 15→19/21, fixing boundary/value/proxy failures identified in audit; hidden80 not increased beyond B (C20, D/E/F21), showing verification primarily improves correctness/persistence rather than raw discovery count on known regression.
- **Adaptive search ablation BA** historical budget500: 22/27 hidden, 27/36 construction, 86.1% accuracy, hall5.04%, best individual layer on historical.
- **On fresh unseen:** verification layers **do not improve** hidden discovery over B (B14/26 vs C11, D/E/F12); reserving 20% action budget for verification and triggering uncertainty/abstention reduce construction/discovery. This is the key negative result: known-regression gains do not generalize to fresh qualification.
- **Easiest/hardest fresh mechanisms:** modular/delayed/boolean successes; monotonic counters, interacting/novel compositions and rare/deep mechanisms often fail; fresh hidden 26 includes rare-visible? denominator includes fresh_rare_exception2; genuine requires latent vars. The target 70% is not met (best53.8%).

## Interpretation

Phase22 improved **reliability and long-horizon soundness of known mechanisms** and fixed crashes, but did not solve the fundamental fresh generalization/representation/validation problem. Adaptive deep search is the strongest algorithmic addition; rule verification fixes boundary overfit; state/relationship/invariant/uncertainty layers have mixed/negative tradeoffs. Next research should target fresh generalization and trigger/observed-effect synthesis, not add more templates blindly.
