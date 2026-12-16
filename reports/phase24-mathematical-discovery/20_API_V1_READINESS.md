# API V1 Readiness
## Ultimate API V1 requirements vs best Phase24 evidence (full B100 unless noted)
| Requirement | Best evidence | Status |
|---|---|---|
| ≥80% unfamiliar construction in declared scope | B 38/100 (38% all; hidden-scope construction not 80%); best staged subset B 11/20=55% at 500; historical Phase23 regression numbers do not transfer | **FAIL** |
| ≥95% strict80 on qualified | hidden-scope B 12/75 (16%); all-env complete80 B 38/100 (includes controls); staged subset B at 500 11/20=55% | **FAIL** |
| ≥99.95% individual transition accuracy | overall B accuracy 63.55%; even controls ~99% only; no high-confidence scope | **FAIL** |
| <0.1% silent hallucination | best full config A 26.76% (B 28.33%, H/I 26.40%); staged C/E at 500 ~8%; far above | **FAIL** |
| ≥90% useful coverage | A 87.19%, B 88.67% (fail 90%); H/I 76.52%; some staged ~93% but low accuracy | **FAIL** |
| 3× end-to-end economic improvement | no 3×/5× savings; B wall 12.77 s vs A 8.37 s for +3 hidden discoveries; memory unproven | **UNPROVEN** |
| No observed crashes | 0 errors/timeouts main B100; staged budget500 had 1–6 timeouts for A–I; timeouts remain failures | **FAIL** (timeouts) / partial |
| Demonstrated knowledge accumulation | memory functional; curriculum no monotonic/lasting improvement; D adversarial no gain | **UNPROVEN / FAIL** |
| Negative transfer detection ≥95% | controlled injected bad pattern revoked/not re-retrieved, but no eval-scale rate; curriculum rejections only in training | **UNPROVEN** |
| False SAFE on tested safety cases=0 | stochastic ambiguous zeroFS 5/5; hidden-scope false-SAFE 17,186–24,989 accepted wrong predictions | **FAIL overall** (limited safety subset pass only) |

## Phase24 research targets
- Fresh hidden-state discovery 70%: **16.0%** (12/75). Unfamiliar construction 75%: **38.0%** (38/100). Strict80 75%: **16%** hidden / 38% overall. Strict1000 60%: **9.3%** hidden (7/75). Silent hallucination <2%: **26.8–28.3%** full B100 (best staged C 8.07%). Coverage ≥85%: A/B/C/E/F/G pass; H/I fail. Correct hypothesis generation 85%: template proxies max 29/75 (39%). Crashes 0: main 0 errors; timeouts at high-budget staged. Observation reduction 2×: not shown. Oracle sample shows full-state exposure 80% accuracy/6/10 complete80 and extra budget 60.3%/5/10, still below targets.
- Uncertainty/denominators: full fresh n=100 (75 hidden, 20 controls, 5 ambiguous), budget100 all configs; staged n=20 subset (15 hidden) at budgets 10–500; curriculum n=20 heldout (18 hidden) at 5 checkpoints; oracle n=10 failed. Small n in staged/curriculum/oracle means uncertainty intervals are wide; observed failure to meet high targets is decisive, gains are modest/uncertain.

## Decision
**NO GO for production/API V1.** **CONDITIONAL GO for research** on the Phase24 B direction (predictive latent-state/history representations), with C synthesis retained selectively and H/I certificate/ledger/abstention retained for safety instrumentation. Do not deploy or claim knowledge accumulation/negative-transfer detection or fresh generalization at API V1 confidence.
