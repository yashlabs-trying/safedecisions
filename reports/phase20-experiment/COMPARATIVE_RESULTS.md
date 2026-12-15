# Comparative Benchmark Results

384 runs: 24 environments × 4 configurations × 4 budgets. All runs completed with zero errors in **205.6 s** total (under the 45-minute cap). Frozen implementation `9733750`; raw records in `raw/phase20_results.json`; summaries in `raw/phase20_summaries.json`.

## Overall (24 environments, dev + held-out)

Columns: construction success; held-out transition accuracy; useful prediction coverage; precision; silent hallucination (wrong/emitted); strict open-loop transition accuracy at 10/40/80 steps.

| Config | Budget | Construction success | Held-out acc | Coverage | Precision | Silent hall. | OL10 | OL40 | OL80 |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| A | 10 | 0/24 (0.0%) | 67.8% | 100.0% | 67.8% | 32.2% | 68.3% | 46.6% | 42.7% |
| B | 10 | 2/24 (8.3%) | 73.6% | 98.8% | 74.5% | 25.5% | 80.4% | 60.6% | 56.5% |
| C | 10 | 1/24 (4.2%) | 68.8% | 96.5% | 71.2% | 28.8% | 71.7% | 56.4% | 53.3% |
| D | 10 | 1/24 (4.2%) | 66.0% | 97.2% | 67.9% | 32.1% | 67.5% | 48.5% | 45.3% |
| A | 25 | 4/24 (16.7%) | 84.0% | 100.0% | 84.0% | 16.0% | 90.4% | 78.0% | 76.4% |
| B | 25 | **8/24 (33.3%)** | 85.2% | 98.8% | 86.2% | 13.8% | 87.5% | 77.7% | 74.5% |
| C | 25 | 7/24 (29.2%) | 81.5% | 95.8% | 85.1% | 14.9% | 86.7% | 76.1% | 73.1% |
| D | 25 | 6/24 (25.0%) | 79.9% | 95.8% | 83.5% | 16.5% | 86.7% | 75.2% | 72.3% |
| A | 50 | 12/24 (50.0%) | 92.1% | 100.0% | 92.1% | 7.9% | 94.2% | 87.4% | 87.1% |
| B | 50 | 12/24 (50.0%) | 88.2% | 98.8% | 89.3% | 10.7% | 94.6% | 84.5% | 83.4% |
| C | 50 | 11/24 (45.8%) | 84.2% | 93.5% | 90.1% | 9.9% | 87.1% | 79.1% | 77.8% |
| D | 50 | 11/24 (45.8%) | 84.5% | 93.5% | 90.4% | 9.6% | 89.6% | 79.5% | 78.1% |
| A | 100 | 17/24 (70.8%) | 87.3% | 91.7% | 95.2% | 4.8% | 90.8% | 86.7% | 85.9% |
| B | 100 | 17/24 (70.8%) | **90.9%** | 96.2% | 94.4% | 5.6% | 93.8% | 90.4% | 89.4% |
| C | 100 | 17/24 (70.8%) | 87.2% | 90.9% | 95.9% | 4.1% | 87.5% | 85.8% | 84.9% |
| D | 100 | 16/24 (66.7%) | 87.3% | 90.9% | 96.0% | 4.0% | 87.5% | 85.8% | 84.9% |

## Held-out split (12 fresh environments; primary generalization evidence)

| Config | Budget | Construction success | Held-out acc | Coverage | Precision | Silent hall. | OL10 | OL40 | OL80 |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| A | 10 | 0/12 (0.0%) | 62.1% | 100.0% | 62.1% | 37.9% | 50.0% | 31.5% | 28.1% |
| B | 10 | 0/12 (0.0%) | **69.4%** | 97.6% | 71.1% | 28.9% | 70.8% | 46.0% | 42.8% |
| C | 10 | 0/12 (0.0%) | 64.0% | 96.2% | 66.5% | 33.5% | 57.5% | 38.3% | 35.6% |
| D | 10 | 0/12 (0.0%) | 64.3% | 100.0% | 64.3% | 35.7% | 56.7% | 40.8% | 36.7% |
| A | 25 | 1/12 (8.3%) | 79.1% | 100.0% | 79.1% | 20.9% | 86.7% | 68.8% | 65.3% |
| B | 25 | **2/12 (16.7%)** | 80.3% | 97.6% | 82.3% | 17.7% | 80.8% | 66.0% | 59.8% |
| C | 25 | 2/12 (16.7%) | 75.5% | 94.8% | 79.7% | 20.3% | 80.0% | 64.6% | 58.9% |
| D | 25 | 2/12 (16.7%) | 74.2% | 94.8% | 78.3% | 21.7% | 80.0% | 64.6% | 58.9% |
| A | 50 | 4/12 (33.3%) | 86.4% | 100.0% | 86.4% | 13.6% | 88.3% | 77.7% | 76.8% |
| B | 50 | 4/12 (33.3%) | 85.5% | 97.6% | 87.7% | 12.3% | 89.2% | 77.3% | 76.4% |
| C | 50 | 4/12 (33.3%) | 82.1% | 92.6% | 88.7% | 11.3% | 80.0% | 71.9% | 70.2% |
| D | 50 | 4/12 (33.3%) | 82.1% | 92.6% | 88.6% | 11.4% | 85.0% | 72.7% | 70.7% |
| A | 100 | 8/12 (66.7%) | 84.9% | 91.7% | 92.7% | 7.3% | 90.0% | 84.6% | 82.2% |
| B | 100 | 8/12 (66.7%) | **86.1%** | 94.8% | 90.9% | 9.1% | 94.2% | 87.1% | 84.8% |
| C | 100 | 8/12 (66.7%) | 83.0% | 89.8% | 92.3% | 7.7% | 86.7% | 82.3% | 80.4% |
| D | 100 | 7/12 (58.3%) | 82.6% | 89.8% | 91.9% | 8.1% | 86.7% | 82.3% | 80.4% |

Dev split for comparison (success counts in budget order 10/25/50/100): A = 0/3/8/9, B = 2/6/8/9, C = 1/5/7/9, D = 1/4/7/9. B's clearest construction gain is at sparse budgets: dev success 0→2 at B=10 and 3→6 at B=25; holdout 1→2 at B=25. At B=50/100 holdout construction success is unchanged for B/C vs A; D loses one at B=100.

## Held-out category at budget 100

| Category | Config | Success | Held-out acc | Coverage | Silent hall. | OL80 | Rules contradicted |
|---|---|---:|---:|---:|---:|---:|---:|
| familiar_structure | A | 3/3 | 100.0% | 100.0% | 0.0% | 100.0% | 0 |
| familiar_structure | B | 3/3 | 100.0% | 100.0% | 0.0% | 100.0% | 2 |
| familiar_structure | C | 3/3 | 100.0% | 100.0% | 0.0% | 100.0% | 2 |
| familiar_structure | D | 2/3 | 97.9% | 100.0% | 2.1% | 100.0% | 0 |
| unfamiliar_mechanisms | A | 3/3 | 100.0% | 100.0% | 0.0% | 100.0% | 0 |
| unfamiliar_mechanisms | B | 3/3 | 100.0% | 100.0% | 0.0% | 100.0% | 3 |
| unfamiliar_mechanisms | C | 3/3 | 100.0% | 100.0% | 0.0% | 100.0% | 3 |
| unfamiliar_mechanisms | D | 3/3 | 100.0% | 100.0% | 0.0% | 100.0% | 3 |
| hidden_latent | A | 0/3 | 54.0% | 66.7% | 19.1% | 55.8% | 0 |
| hidden_latent | B | 0/3 | **70.6%** | 79.2% | 10.8% | **68.3%** | 2 |
| hidden_latent | C | 0/3 | 57.9% | 59.4% | **2.5%** | 50.8% | 4 |
| hidden_latent | D | 0/3 | 57.9% | 59.4% | **2.5%** | 50.8% | 4 |
| interacting_rules | A | 2/3 | **85.8%** | 100.0% | **14.2%** | **72.9%** | 0 |
| interacting_rules | B | 2/3 | 74.0% | 100.0% | 26.0% | 70.8% | 4 |
| interacting_rules | C | 2/3 | 74.0% | 100.0% | 26.0% | 70.8% | 4 |
| interacting_rules | D | 2/3 | 74.4% | 100.0% | 25.6% | 70.8% | 3 |

At budget 10 on the held-out split, B improves unfamiliar mechanisms from 59.4% to 77.7% accuracy and interacting rules from 49.4% to 57.5%, while OL80 improves overall from 42.7% to 56.5%. At budget 100, hidden construction remains 0/3 for every configuration; all familiar/unfamiliar holdout environments are solved by A/B/C (D fails one due a reward regression).

## Success sets at budget 100 (held-out)

- A, B, C: 8/12 successes (`energy`, `latch`, `grid`, `entity`, `threshold`, `unique`, `climate`, `stages`); missing all 3 hidden and `craft`.
- D: 7/12; additionally misses `grid` because its reward rule became `(v0+v1)<=5 ? 0 : 1` instead of the true `v0>=3 && v1>=3`, while action rules stayed exact.
- At budget 10 there are no construction successes; at budget 25 B/C/D add `threshold` over A; at budget 50 all four solve the same 4/12.

## Interpretation

1. **Aggressive falsification (B) is the only mechanism with a clear positive marginal effect, and it is budget-dependent.** It improves sparse-budget accuracy, open-loop 80 accuracy, hallucination, and construction success; it also reaches the same high-budget success as A using fewer real actions. It is not uniformly better: at B=50 overall accuracy is 3.9 pp lower than A because two environments (`produce` dev, `craft` holdout) regressed when extra counterexample evidence changed synthesis.
2. **Cross-rule interrogation (C) does not add accuracy over B at any budget.** It costs falsification budget, lowers useful coverage and accuracy, and reduces or leaves construction success unchanged. It does detect hidden-state insufficiency more reliably (all 6 hidden envs at B=100 vs 3/6 for B; 3/3 held-out hidden vs 2/3 for B) and can sharply lower hidden-state hallucination, but by gating more and covering less.
3. **Whole-environment adversarial testing (D) does not add construction success.** It detects the most contradictions (220 total vs 179 B, 164 C), slightly improves accepted accuracy/precision at B=100 overall, but loses one held-out success and one overall success at B=100, with higher CPU. Its whole-environment probes generated 99 contradictions, but also skewed evidence in `grid`/`produce`/`craft` without improving synthesis.
4. **No configuration discovers hidden latent state.** Hidden construction success is 0 at all budgets/configurations; hidden insufficient-state detection is not the same as hidden-state discovery.
5. Results are based on 24 environments/12 held-out; differences are descriptive, with substantial per-environment variance (e.g., parity +66.9 pp for B vs A at B=100 due A's blanket refusal; craft −35.6 pp). They do not establish broad benchmark-level superiority beyond the tested protocol. No blanket refusal occurred for B/C/D; A had 2 all-refusal environments at B=100.
