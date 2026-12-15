# Accuracy-versus-Coverage Analysis

## How refusal/gating works

- **A (baseline):** emits predictions only if Phase17 returns a `LearnedWorldModel` with status not `UNKNOWN`; otherwise it refuses the whole environment (`all_refusal`). A does not separately gate individual rules.
- **B/C/D:** after probes and re-synthesis, each action label is `SURVIVED`, `INSUFFICIENT`, or `CONTRADICTED`. `GatedModel` emits only for `SURVIVED` actions and abstains per action when evidence is absent, synthesis is unresolved for that action, or the final model contradicts observed evidence for it. If reward/termination synthesis is unresolved, the whole model is abstained. A predicted rejection (`precondition false`) is emitted and scored, not treated as abstention.
- **Primary construction success requires full useful coverage and exactness on both held-out trajectories**, so abstaining on everything cannot score as success. `all_refusal` reports zero-coverage runs; `raw_construction_success` reports ungated Phase17-style exactness separately in raw JSON.

## Budget 100 — accuracy, useful coverage, and silent hallucination

### Overall (24 envs)

| Config | Held-out acc (exact/total) | Useful coverage | Precision among emitted | Silent hallucination | Correct-pred. coverage | Accepted accuracy | Accepted coverage | All-refusal envs | Hallucinating envs | Success |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 87.3% | 91.7% | 95.2% | 4.8% | 87.3% | 94.2% | 55.8% | 2 | 5 | 17/24 |
| B | **90.9%** | **96.2%** | 94.4% | 5.6% | **90.9%** | 96.7% | **59.5%** | 0 | 5 | 17/24 |
| C | 87.2% | 90.9% | 95.9% | 4.1% | 87.2% | 97.4% | 57.4% | 0 | 3 | 17/24 |
| D | 87.3% | 90.9% | 96.0% | **4.0%** | 87.3% | **98.9%** | 56.6% | 0 | 3 | 16/24 |

### Held-out split (12 fresh envs)

| Config | Held-out acc | Useful coverage | Precision | Silent hallucination | Correct-pred. coverage | Accepted accuracy | Accepted coverage | All-refusal envs | Hallucinating envs | Success |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 84.9% | 91.7% | 92.7% | 7.3% | 84.9% | 90.4% | 54.0% | 1 | 3 | 8/12 |
| B | **86.1%** | **94.8%** | 90.9% | 9.1% | **86.1%** | 95.2% | **55.6%** | 0 | 3 | 8/12 |
| C | 83.0% | 89.8% | 92.3% | 7.7% | 83.0% | 95.6% | 53.7% | 0 | 2 | 8/12 |
| D | 82.6% | 89.8% | 91.9% | 8.1% | 82.6% | **97.7%** | 52.2% | 0 | 3 | 7/12 |

### What the tradeoff means

- **B is not a blanket-refusal win.** It has 0 all-refusal envs and increases useful coverage from 91.7% to 96.2% overall (holdout 91.7%→94.8%) while raising overall accuracy; however, on the held-out split its precision drops (92.7%→90.9%) and silent hallucination rises (7.3%→9.1%) because it emits on partial hidden models that A refused wholesale. At sparse budgets (10/25) B reduces hallucination and raises correct-prediction coverage overall (e.g., B=10: accuracy 67.8→73.6, hallucination 32.2→25.5, OL80 42.7→56.5).
- **C/D trade coverage for lower hallucination/error.** At B=100 overall, C/D cut hallucination to 4.1%/4.0% and improve accepted accuracy (97.4%/98.9% vs 94.2% A, 96.7% B), but useful coverage is 90.9% (lower than A's 91.7% and B's 96.2%) and construction success is not higher (C 17, D 16 vs A/B 17). On held-out hidden envs, C/D cut silent hallucination to 2.5% from A's 19.1% but reduce useful coverage from 66.7% to 59.4% and still score 0/3 hidden construction.
- **No correct rules were incorrectly rejected by our metric** (`correct_rules_incorrectly_rejected = 0` across B/C/D in all 288 runs): every action gated off had an ungated final rule that was not exact on held-out occurrences. Gated non-`SURVIVED` action instances across all 96 runs per config: A 6 (whole-model unknowns), B 6, C 18, D 17. B's gains therefore mostly come from better evidence/synthesis, not from rejecting correct rules or abstaining often.
- **Blanket refusal check:** A has all-refusal runs on hidden worlds at B=100 (2/24 overall; 1/12 holdout) where exhaustive evidence produced an UNKNOWN model; B/C/D have 0/24 all-refusal runs, but their partial gating lowers coverage and does not find hidden state. Success metric requires full coverage, so no configuration can masquerade as solved by refusing.

## Accuracy vs coverage across budgets (overall)

| Budget | Config | Accuracy | Coverage | Precision | Hallucination | Success |
|---:|---|---:|---:|---:|---:|---:|
| 10 | A | 67.8% | 100.0% | 67.8% | 32.2% | 0/24 |
| 10 | B | 73.6% | 98.8% | 74.5% | 25.5% | 2/24 |
| 10 | C | 68.8% | 96.5% | 71.2% | 28.8% | 1/24 |
| 10 | D | 66.0% | 97.2% | 67.9% | 32.1% | 1/24 |
| 25 | A | 84.0% | 100.0% | 84.0% | 16.0% | 4/24 |
| 25 | B | 85.2% | 98.8% | 86.2% | 13.8% | 8/24 |
| 25 | C | 81.5% | 95.8% | 85.1% | 14.9% | 7/24 |
| 25 | D | 79.9% | 95.8% | 83.5% | 16.5% | 6/24 |
| 50 | A | 92.1% | 100.0% | 92.1% | 7.9% | 12/24 |
| 50 | B | 88.2% | 98.8% | 89.3% | 10.7% | 12/24 |
| 50 | C | 84.2% | 93.5% | 90.1% | 9.9% | 11/24 |
| 50 | D | 84.5% | 93.5% | 90.4% | 9.6% | 11/24 |
| 100 | A | 87.3% | 91.7% | 95.2% | 4.8% | 17/24 |
| 100 | B | 90.9% | 96.2% | 94.4% | 5.6% | 17/24 |
| 100 | C | 87.2% | 90.9% | 95.9% | 4.1% | 17/24 |
| 100 | D | 87.3% | 90.9% | 96.0% | 4.0% | 16/24 |

All three new mechanisms are safe against blanket refusal (0 all-refusal envs) and none rejects a genuinely correct final action rule under our definition. The binding limitation is **useful correctness**, not refusal volume: at B=100 the accuracy ceiling is dominated by hidden environments (C/D 57.9% holdout) and one interacting environment (`craft`, which all configurations fail; accuracy is 57.5% for A, 21.9% for B/C and 23.1% for D), not by excessive abstention.
