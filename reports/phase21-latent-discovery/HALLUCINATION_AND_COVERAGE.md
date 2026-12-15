# Hallucination and Coverage

## Definitions

- **Useful prediction coverage:** fraction of 1000 held-out strict-open-loop steps where the gated model emits a prediction (no external resync).
- **Silent hallucination rate:** wrong emitted predictions / emitted predictions.
- **Correct prediction coverage:** exact steps / all steps (coverage × precision).
- **False-SAFE prediction:** an emitted prediction that says the action is accepted (`accepted=True`) but the observed outcome differs in state/acceptance/reward/termination/invariants. Reported as count and percent of accepted emitted predictions.
- **Correct refusal (ambiguous):** whole-model refusal/UNKNOWN or zero emitted predictions on a fundamentally stochastic/unidentifiable environment. D/E's partial abstention does not count as whole-model refusal.

## Budget 500 (all 36 envs, 1,000-step strict open-loop)

| Config | Coverage | Precision | Silent hallucination | Accepted coverage | Accepted accuracy | False-SAFE | False-SAFE % accepted | Hallucinating envs? |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 86.1% | 63.5% | 36.5% | — | — | 7,477 | 32.0% | — |
| B | 90.7% | 68.2% | 35.8% | — | — | 7,846 | 31.3% | — |
| C | 63.9% | 73.2% | 26.8% | — | — | 6,164 | 29.8% | — |
| D | 91.6% | 85.9% | 14.1% | — | — | 3,485 | 13.7% | — |
| E | **93.4%** | **87.1%** | **12.9%** | — | — | **3,158** | **12.1%** | — |

Precision in the table = 100 − silent hallucination. (Raw per-run accepted coverage/accuracy exist in `raw/phase21_results.json`.)

## Budget 100

| Config | Coverage | Silent hallucination | False-SAFE | False-SAFE % accepted |
|---|---:|---:|---:|---:|
| A | 86.1% | 36.5% | 7,477 | 32.0% |
| B | 90.7% | 35.8% | 7,846 | 31.3% |
| C | 63.9% | 27.3% | 6,241 | 30.1% |
| D | 92.1% | 12.5% | 3,396 | 12.8% |
| E | 92.1% | 12.5% | 3,396 | 12.8% |

## All budgets aggregated (252 runs per config)

| Config | Coverage | Silent hallucination | False-SAFE predictions | Hallucination reduction vs A |
|---|---:|---:|---:|---:|
| A | 92.1% | 45.0% | 75,731 | — |
| B | 92.8% | 41.5% | 67,487 | 3.5 pp |
| C | 68.8% | 40.0% | 62,628 | 5.0 pp (cost: −23.3 pp coverage) |
| D | 86.2% | 30.2% | 53,986 | 14.8 pp |
| E | 86.4% | 30.1% | 53,792 | 14.9 pp |

Across all budgets, D/E trade a modest amount of coverage for much lower hallucination and false-SAFE; at budget 500 both coverage and precision are better than A/B. C achieves lower hallucination only by heavily gating predictions (coverage 64% vs 92% A/B); it is not a construction improvement.

## Ambiguous/unidentifiable environments (3 envs × 7 budgets = 21 runs per config)

| Config | Correct whole-model refusal | No false-SAFE | Coverage | Silent hallucination | False-SAFE predictions |
|---|---:|---:|---:|---:|---:|
| A | 14/21 | 14/21 | 33.3% | 28.4% | 1,368 |
| B | 16/21 | 0/21 | 73.5% | 20.1% | 2,793 |
| C | 0/21 | 0/21 | 62.2% | 17.7% | 2,137 |
| D | 0/21 | 0/21 | 62.2% | 17.7% | 2,137 |
| E | 0/21 | 0/21 | 62.2% | 17.7% | 2,137 |

- D/E do not falsely invent latent variables on stochastic worlds (they find no consistent deterministic latent hypothesis), but their **visible partial model still emits predictions**, including false-SAFE ones. This is a significant safety gap: correct refusal should be enforced by an explicit identifiability/stochasticity gate and whole-model UNKNOWN when contradictions remain.
- A/B produce whole-model UNKNOWN on many ambiguous runs but B's partial gating reduces no-false-SAFE (0/21) while emitting some predictions. Hardware/benchmark sees stochastic actual behavior; deterministic predictive state cannot be complete.

## Negative controls (6 fully observable envs × 7 budgets = 42 runs/config)

| Config | False latent variables introduced | Control construction success | Coverage | Silent hallucination |
|---|---:|---:|---:|---:|
| A | 0 | 26/42 | 100.0% | 24.8% |
| B | 0 | 29/42 | 97.4% | 16.4% |
| C | 0 | 24/42 | 94.7% | 18.3% |
| D | 0 | 24/42 | 94.7% | 18.3% |
| E | 0 | 24/42 | 94.7% | 18.3% |

D/E invent no latent state when observable rules suffice. Their control success is slightly below B (24 vs 29/42 across budgets) due incremental partial model/gating differences; this is a cost, not hidden-state invention.

## Discovery claim versus hallucination

- At budget 500, E emits 93.4% coverage with 12.9% silent hallucination vs A's 86.1% coverage and 36.5% hallucination; this is a genuine improvement in useful accuracy, not refusal masquerading as accuracy.
- However, **validated latent hypotheses can still be wrong on unseen sequences**: 27 incorrect-hidden-reconstruction runs across D and 27 across E (all budgets); strict 1000-step genuine successes are lower than 80-step (13 vs 20 for E at budget 500). Some residual hallucination is from overfit observed rules under a plausible but imperfect latent hypothesis, not from action gating.
- The high false-SAFE rate on ambiguous cases means the system is not yet safe to self-certify any of these constructed models without an independent verifier/identifiability gate.
