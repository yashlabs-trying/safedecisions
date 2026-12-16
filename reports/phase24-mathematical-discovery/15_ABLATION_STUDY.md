# Ablation Study
## Main comparison (full fresh 100, B100)
All configs retain Phase23 D base. Incremental additions: B = A + predictive latent-state features; C = A + generalized synthesis; D = A + intelligent experiment selection; E = B+C+D; F = E + evolution; G = F + composition; H = G + persistent memory (isolated blank store in main benchmark); I = H + transfer protection/certificate/ledger/uncertainty.

| Addition | Config | Hidden discovery | Construction | Validated latent used (precision) | Strict1000 | Hallucination % | Timeouts |
|---|---|---:|---:|---:|---:|---:|---:|
| Baseline Phase23 D | A | 9/75 | 35/100 | 33 (27.3%) | 6/75 | 26.76 | 0 |
| PSR latent features | B | **12/75** | **38/100** | 38 (31.6%) | **7/75** | 28.33 | 0 |
| Conditional synthesis | C | 8/75 | 34/100 | 36 (22.2%) | 5/75 | 29.39 | 0 |
| Intelligent experiments | D | 4/75 | 30/100 | 33 (12.1%) | 1/75 | 31.23 | 0 |
| B+C+D | E | 5/75 | 31/100 | 45 (11.1%) | 1/75 | 33.55 | 0 |
| + Evolution | F | 6/75 | 32/100 | 45 (13.3%) | 1/75 | 33.51 | 0 |
| + Composition | G | 6/75 | 32/100 | 45 (13.3%) | 1/75 | 33.64 | 0 |
| + Memory | H | 6/75 | 32/100 | 45 (13.3%) | 1/75 | 26.40 | 0 |
| + Transfer protection | I | 6/75 | 32/100 | 45 (13.3%) | 1/75 | 26.40 | 0 |

## Staged budget ablation (20-env v0 subset; hidden denominator 15)
| Budget | Config | Hidden discovery | Construction | Coverage % | Accuracy % | Hallucination % | Timeouts |
|---:|---|---:|---:|---:|---:|---:|---:|
| 10 | A | 0/15 | 1/20 | 98.4 | 39.8 | 59.6 | 0 |
| 10 | B | 0/15 | 1/20 | 98.4 | 39.8 | 59.6 | 0 |
| 10 | C | 0/15 | 1/20 | 98.4 | 39.8 | 59.6 | 0 |
| 10 | D | 0/15 | 1/20 | 98.4 | 39.8 | 59.6 | 0 |
| 10 | E | 0/15 | 1/20 | 98.4 | 39.8 | 59.6 | 0 |
| 25 | A | 1/15 | 2/20 | 92.1 | 41.9 | 54.5 | 0 |
| 25 | B | 1/15 | 2/20 | 90.4 | 41.9 | 53.7 | 0 |
| 25 | C | 1/15 | 2/20 | 85.4 | 41.7 | 51.2 | 0 |
| 25 | D | 1/15 | 2/20 | 84.1 | 40.4 | 52 | 0 |
| 25 | E | 1/15 | 2/20 | 89.2 | 40.6 | 54.4 | 0 |
| 50 | A | 0/15 | 4/20 | 86.8 | 49.5 | 42.9 | 0 |
| 50 | B | 0/15 | 4/20 | 86.8 | 53 | 38.9 | 0 |
| 50 | C | 0/15 | 4/20 | 83.3 | 50.2 | 39.7 | 0 |
| 50 | D | 0/15 | 4/20 | 93.4 | 49.4 | 47.2 | 0 |
| 50 | E | 1/15 | 5/20 | 91.9 | 50.5 | 45 | 0 |
| 100 | A | 1/15 | 6/20 | 85 | 55 | 35.3 | 0 |
| 100 | B | 2/15 | 7/20 | 88.4 | 57 | 35.4 | 0 |
| 100 | C | 1/15 | 6/20 | 81.9 | 55.8 | 31.9 | 0 |
| 100 | D | 2/15 | 7/20 | 85.2 | 55.5 | 34.9 | 0 |
| 100 | E | 3/15 | 8/20 | 93.4 | 57.8 | 38.2 | 0 |
| 250 | A | 4/15 | 8/20 | 75 | 62 | 17.3 | 1 |
| 250 | B | 6/15 | 10/20 | 78.3 | 65.4 | 16.5 | 1 |
| 250 | C | 5/15 | 9/20 | 66.8 | 59.5 | 11 | 3 |
| 250 | D | 3/15 | 7/20 | 78.2 | 58.1 | 25.7 | 1 |
| 250 | E | 5/15 | 9/20 | 73.6 | 58.3 | 20.8 | 3 |
| 500 | A | 5/15 | 9/20 | 75 | 62.7 | 16.5 | 1 |
| 500 | B | 7/15 | 11/20 | 78.3 | 66 | 15.7 | 1 |
| 500 | C | 6/15 | 10/20 | 70.2 | 64.5 | 8.1 | 3 |
| 500 | D | 5/15 | 9/20 | 71.5 | 62.5 | 12.7 | 2 |
| 500 | E | 6/15 | 10/20 | 68.6 | 63.2 | 7.9 | 4 |
(At 500 the omitted F–I rows are 5/15 hidden, 9/20 construction, 58.6% coverage, 6 timeouts; at 250 F/G 5/15 hidden, 9/20 construction, 76.5% coverage, 3 timeouts, H/I 5/15, 9/20, 71.5%, 3 timeouts. Full A–I table is in `raw/derived_summary.json` and the raw staged file. H/I memory was blank in this benchmark.)

## Conclusions
- **B is the largest measurable improvement** on the main fresh benchmark (+3 hidden, +3 construction, +1 multischedule mechanism recovery); it is also best at staged budgets 250/500. However its hallucination is not better than A and strict1000 remains 7/75.
- **C** has a real but mixed mechanism-synthesis effect: solves some conditional-effect rules and lowers hallucination at budget 500, but fitting overhead/timeouts and validation false positives prevent aggregate gains.
- **D** is harmful as implemented at B100; active falsification spent actions and did not reject wrong proxies. **E** adds validation coverage (45 latent lineages) but precision collapses; more machinery is not better.
- **F/G/H/I** add mechanics with no fresh benefit; H/I uncertainty reduces coverage/hallucination but not strict success. No individual removal beyond configs A–I was run, and not all configs were run at every budget on the full 100; these are honest limitations of the staged ablation.
