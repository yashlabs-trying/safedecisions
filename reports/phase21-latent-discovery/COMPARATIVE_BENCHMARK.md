# Comparative Benchmark Results (Configurations A–E)

## Protocol

- 36 environments: 30 hidden-mechanism environments + 6 fully observable negative controls.
  - Hidden: 4 boolean flags, 4 counters, 4 previous-action dependencies, 4 internal modes, 4 delayed effects, 3 modular counters, 4 interacting hidden variables, 3 fundamentally ambiguous/stochastic = 30.
  - 27 deterministic hidden cases + 3 ambiguous cases; 6 controls.
  - Split: 18 dev / 18 held-out (15 hidden + 3 controls each; 50% held-out).
- Nested real-action budgets: 5, 10, 20, 50, 100, 250, 500.
- 5 configurations × 7 budgets × 36 envs = **1,260 runs**, completed in **211.5 s** total (sequential, CPU only).
- Frozen implementation: commit `75b0fa4`; `evidence/benchmark_manifest.json`; raw records: `raw/phase21_results.json`; every hypothesis attempt: `raw/hypothesis_attempts.jsonl.gz`.

### Primary definitions

- **Genuine hidden discovery:** hidden non-ambiguous env; final model has automatically introduced at least one latent variable; latent hypothesis passed independent fresh-sequence validation; strict open-loop **80-step complete** on an independent 1000-step held-out action schedule (no resync). Stricter 1000-step complete is reported separately.
- **Construction success:** strict open-loop 80-step complete (emitted and exact every step). Blanket refusal scores 0.
- **A** Phase17 original; **B** Phase20 aggressive falsification; **C** B + incremental partial-model construction; **D** C + contradiction-driven latent-state hypothesis generation; **E** D + information-gain experiment selection.
- **A/B** are frozen Phase20 implementations invoked unchanged on the Phase21 environments (except a wrapper retry at budget 5 when Phase17 exceeded the cap by one action; Phase20 baseline actually executed ≤ cap).

## Overall by budget (all 36 envs; discovery denominator = 27 deterministic hidden envs)

| Budget | Config | Genuine hidden discovery (80-step) | Strict 1000-step genuine | Construction success | Held-out acc (1000 steps) | Coverage | Silent hallucination |
|---:|---|---:|---:|---:|---:|---:|---:|
| 5 | A | 0/27 | 0 | 0/36 | 33.3% | 100.0% | 66.7% |
| 5 | B | 0/27 | 0 | 0/36 | 40.9% | 97.0% | 57.8% |
| 5 | C | 0/27 | 0 | 1/36 | 17.3% | 64.2% | 73.1% |
| 5 | D | 0/27 | 0 | 1/36 | 17.3% | 64.2% | 73.1% |
| 5 | E | 0/27 | 0 | 1/36 | 17.3% | 64.2% | 73.1% |
| 10 | A | 0/27 | 0 | 0/36 | 49.1% | 100.0% | 50.9% |
| 10 | B | 0/27 | 0 | 2/36 | 51.0% | 95.3% | 46.5% |
| 10 | C | 0/27 | 0 | 1/36 | 43.6% | 88.7% | 50.8% |
| 10 | D | 0/27 | 0 | 1/36 | 38.3% | 86.0% | 55.4% |
| 10 | E | 0/27 | 0 | 1/36 | 38.3% | 86.0% | 55.4% |
| 20 | A | 0/27 | 0 | 3/36 | 53.5% | 94.4% | 43.3% |
| 20 | B | 0/27 | 0 | 4/36 | 56.1% | 93.4% | 40.0% |
| 20 | C | 0/27 | 0 | 2/36 | 42.1% | 72.2% | 41.7% |
| 20 | D | **3/27** | 1 | 5/36 | 55.2% | 91.3% | 39.5% |
| 20 | E | **3/27** | 1 | 5/36 | 55.2% | 91.3% | 39.5% |
| 50 | A | 0/27 | 0 | 5/36 | 54.2% | 91.7% | 40.9% |
| 50 | B | 0/27 | 0 | 5/36 | 57.7% | 93.4% | 38.2% |
| 50 | C | 0/27 | 0 | 5/36 | 46.5% | 65.2% | 28.7% |
| 50 | D | **10/27** | 6 | 15/36 | 70.3% | 85.1% | 17.5% |
| 50 | E | **10/27** | 6 | 15/36 | 70.3% | 85.1% | 17.5% |
| 100 | A | 0/27 | 0 | 6/36 | 54.7% | 86.1% | 36.5% |
| 100 | B | 0/27 | 0 | 6/36 | 58.2% | 90.7% | 35.8% |
| 100 | C | 0/27 | 0 | 5/36 | 46.4% | 63.9% | 27.3% |
| 100 | D | **15/27** | 9 | 20/36 | 80.5% | 92.1% | 12.5% |
| 100 | E | **15/27** | 9 | 20/36 | 80.5% | 92.1% | 12.5% |
| 250 | A | 0/27 | 0 | 6/36 | 54.7% | 86.1% | 36.5% |
| 250 | B | 0/27 | 0 | 6/36 | 58.2% | 89.3% | 34.8% |
| 250 | C | 0/27 | 0 | 5/36 | 46.7% | 63.9% | 26.8% |
| 250 | D | **17/27** | 10 | 22/36 | 80.9% | 93.4% | 13.5% |
| 250 | E | **16/27** | 10 | 21/36 | 79.6% | 92.5% | 14.0% |
| 500 | A | 0/27 | 0 | 6/36 | 54.7% | 86.1% | 36.5% |
| 500 | B | 0/27 | 0 | 6/36 | 58.2% | 90.7% | 35.8% |
| 500 | C | 0/27 | 0 | 5/36 | 46.7% | 63.9% | 26.8% |
| 500 | D | **18/27** | 12 | 23/36 | 78.6% | 91.6% | 14.1% |
| 500 | E | **20/27** | 13 | 25/36 | 81.4% | 93.4% | 12.9% |

## Held-out split (fresh environments only)

At budget 500 (18 held-out envs; 14 deterministic hidden + 1 ambiguous + 3 controls):

| Config | Genuine hidden (80-step) | Strict 1000-step genuine | Construction success | Held-out acc | Coverage | Silent hallucination | False-SAFE predictions |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 0/14 | 0 | 3/18 | 58.0% | 88.9% | 34.7% | 3,926 |
| B | 0/14 | 0 | 3/18 | 60.2% | 91.6% | 34.3% | 4,031 |
| C | 0/14 | 0 | 3/18 | 47.8% | 63.0% | 24.2% | 2,741 |
| D | 9/14 | 6 | 12/18 | 78.3% | 93.5% | 16.3% | 1,909 |
| E | **10/14** | 7 | **13/18** | **80.8%** | **95.3%** | 15.2% | **1,776** |

Held-out budget curve for genuine hidden discovery (out of 14 deterministic hidden):

| Budget | D | E |
|---:|---:|---:|
| 5 | 0/14 | 0/14 |
| 10 | 0/14 | 0/14 |
| 20 | 2/14 | 2/14 |
| 50 | 4/14 | 4/14 |
| 100 | 8/14 | 8/14 |
| 250 | **10/14** | 9/14 |
| 500 | 9/14 | **10/14** |

## Overall across all budgets (252 runs per config; hidden discovery denominator 189 = 27×7)

| Config | Genuine hidden discovery | Construction success | Held-out acc | Coverage | Hallucination | False-SAFE predictions | Correct refusal (ambiguous) | False latent invention (controls) | CPU total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 0/189 | 26/252 | 50.6% | 92.1% | 45.0% | 75,731 | 14/21 | 0/42 | 39.8 s |
| B | 0/189 | 29/252 | 54.3% | 92.8% | 41.5% | 67,487 | 16/21 | 0/42 | 20.7 s |
| C | 0/189 | 24/252 | 41.3% | 68.8% | 40.0% | 62,628 | 0/21 | 0/42 | 18.6 s |
| D | 63/189 | 87/252 | 60.2% | 86.2% | 30.2% | 53,986 | 0/21 | 0/42 | 57.9 s |
| E | **64/189** | **88/252** | **60.4%** | **86.4%** | **30.1%** | **53,792** | 0/21 | 0/42 | 73.7 s |

## Hidden mechanism difficulty (genuine discovery at budget 500, D/E; 4 cases per family except modular 3 and ambiguous 3)

| Mechanism family | D | E |
|---|---:|---:|
| Hidden boolean flags | 4/4 | 4/4 |
| Hidden counters | 1/4 | 1/4 |
| Previous-action dependencies | 2/4 | **4/4** |
| Internal modes | 2/4 | 2/4 |
| Delayed effects | 4/4 | 4/4 |
| Modular counters | 3/3 | 3/3 |
| Interacting hidden variables | 2/4 | 2/4 |
| Fundamentally ambiguous/stochastic | 0/3 | 0/3 (correct refusal 0/3; no false-latent invention) |
| Negative controls (no hidden state) | 0 false latent inventions | 0 false latent inventions |

## Key comparative observations

1. **Incremental construction alone (C) does not discover hidden state and is not a better baseline.** It lowers coverage (64% vs 92% A/B) and accuracy; D/E dominate it.
2. **D/E convert contradiction detection into genuine behavioral latent models for a substantial fraction of cases.** At budget 500, E discovers 20/27 (74.1%) overall and 10/14 (71.4%) held-out; D discovers 18/27 (66.7%) overall and 9/14 (64.3%). Under the stricter 1000-step criterion, E reaches 13/27 overall (48.1%) and 7/14 held-out (50.0%).
3. **Discovery begins around 20 actions and scales with budget:** D/E 3/27 at 20, 10/27 at 50, 15/27 at 100, 17/16 at 250, 18/20 at 500 (D/E). At 5–10 actions none are discovered (censored).
4. **Information-guided experimentation (E) vs sequential targeted experimentation (D):** E is slightly better at budget 500 (20 vs 18 overall; 10 vs 9 held-out) and slightly worse at 250 (16 vs 17) with higher CPU. Up to 100 actions they are behavioristically identical in this implementation because most surviving hypothesis pools contain a single candidate by the time validation runs. There is no separately run random-experiment configuration; A/B use random validation and are far worse, while D vs E measures the marginal effect of information gain among targeted tests.
5. **Controls:** D/E introduce **zero** latent variables on all 42 negative-control runs (`false_latent_invention = 0`), but their incremental control accuracy/success is slightly lower than A/B on some budgets (24/42 vs B 29/42 overall). No evidence that D/E invent unnecessary latent state on observable worlds.
6. **Ambiguous environments:** A/B return UNKNOWN/refuse in many runs (14/21 and 16/21 whole-model refusals), while D/E/C never achieve correct whole-model refusal (0/21) and emit partial/wrong predictions (2,137 false-SAFE predictions across 21 ambiguous runs). D/E reduce confidence/coverage on some hidden worlds but need an explicit stochasticity/UNKNOWN gate.
