# Ablation Study

## Main configurations (budget500 historical / sealed / fresh)

Already detailed in `MASTER_REPORT.md`, `HIDDEN_STATE_DISCOVERY_RESULTS.md`, `FRESH_QUALIFICATION.md`. Main sequence:

| Config | Added on top of | Historical gen / strict1000 / construction / acc / hall | Sealed gen / strict1000 / construction / acc / hall | Fresh gen / strict1000 / construction / acc / hall |
|---|---|---|---|---|
| A | frozen Phase21 | 18 / 12 / 23 / 78.6 / 14.1 | 9 / 6 / 14 / 73.5 / 15.7 | 12 / 9 / 14 / 64.3 / 21.0 |
| B | KeyError fix | 21 / 15 / 26 / 85.6 / 6.0 | 12 / 9 / 17 / 78.2 / 7.5 | 14 / 12 / 16 / 70.3 / 12.9 |
| C | B + state/rule/relationship | 20 / 19 / 25 / 82.3 / 6.8 | 9 / 8 / 14 / 73.7 / 8.4 | 11 / 11 / 13 / 64.6 / 13.9 |
| D | C + adaptive deep | 21 / 21 / 26 / 84.4 / 5.0 | 11 / 9 / 16 / 75.7 / 8.1 | 12 / 12 / 14 / 65.7 / 13.6 |
| E | D + uncertainty/cert | 21 / 21 / 26 / 81.6 / 5.15 | 11 / 9 / 14 / 63.2 / 9.5 | 12 / 12 / 12 / 55.7 / 13.55 |
| F | E + invariant/monitor | 21 / 21 / 26 / 81.6 / 5.15 | 11 / 9 / 14 / 63.2 / 9.5 | 12 / 12 / 12 / 55.7 / 13.55 |

Reserve for C–F: 20% of action budget for total≥50; A/B use full budget. This confounds C–F comparison with B: C–F lose 20% construction budget, explaining some fresh/sealed regressions. Even with same fast-fit candidate model, ablations below use reserve for single-layer configs.

## Single-layer ablations (historical budget500; 36 envs each; 3s timeout; fast-fit base)

| Ablation | Layer enabled | Genuine80 /27 | Strict1000 | Construction /36 | Accuracy | Coverage | Hall. | False-SAFE | CPU (s) | Timeouts |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BS | state | 21 | 15 | 26 | 81.5% | 88.5% | 7.99% | 2,142 | 20.6 | 1 |
| BR | rule | 20 | **19** | 25 | 82.3% | 88.3% | 6.79% | 2,157 | 15.4 | 1 |
| BX | relationship | 21 | 15 | 26 | 83.3% | 89.3% | 6.70% | 2,144 | **49.7** | 1 |
| BA | adaptive deep | **22** | 16 | **27** | **86.1%** | 90.7% | 5.04% | 1,633 | 15.4 | 1 |
| BU | cert+uncertainty | 21 | 15 | 26 | 83.3% | 86.5% | **3.72%** | **1,148** | 16.8 | 0 |
| BI | invariant | 21 | 15 | 26 | 83.3% | 89.3% | 6.70% | 2,144 | 13.6 | 1 |
| B (main, original fit) | — | 21 | 15 | 26 | 85.6% | 91.1% | 6.03% | 1,968 | 36.1 | 2 |

Notes: ablation configs use fast-fit (except main B) and reserve20%; they are comparative layer signals, not strict same-fit comparisons to B. Each single layer alone gives at best modest change vs fast-fit baseline (not directly reported in ablations file; BS/BR/BX/BA/BU/BI all around gen20–22, succ25–27); combinations (C/D/E) are non-additive:
- **Adaptive (BA)** strongest: +1–2 hidden, +1 construction, +2.6pp accuracy, lower hall/FS vs other single layers; consistent with D improving C across all three suites.
- **Rule (BR)** best strict1000 19/27: rule verification fixes boundary/value overfit; leading directly to C/D/E/F strict1000 improvements.
- **Cert/uncertainty (BU)** best safety on historical: hall3.72%, FS1,148, ref flagged; coverage86.5%, no discovery gain.
- **State (BS)** triggers need-state and uncertainty but late/limited; no strict1000 gain.
- **Relationship (BX)** highest CPU (49.7s) with no strict1000/construction gain; expensive.
- **Invariant (BI)** no measurable improvement; F=E; maintain optional only.
- F vs E identical; invariant layer did not trigger (0 violations) and adds some fresh timeouts.

## Which layers genuinely improve discovery vs only prevent/reject?

- **Improve discovery/accuracy:** adaptive deep search (D/BA), rule verification (C/BR) via refit; engineering bug fix B (largest).
- **Prevent incorrect acceptance:** certification E/F (stale cert), uncertainty BU/E/F (lower false-SAFE/hall historical) but incomplete ambiguous handling; rule/adaptive also eliminate wrong proxies.
- **Add cost without clear benefit:** relationship BX, invariant BI/F, state BS as standalone; reserve budget hurts fresh/sealed for C–F.
- **Over-abstention risk:** E/F fresh coverage64.4%, construction40%, negative control success0/2 due `verification_unresolved`; over-refusal is not credited as success and lowers end-to-end metrics.

## Recommendation

Base future architecture on **B + selective adaptive/rule verification only when candidate disagreement/uncertainty justifies reserved actions**; do not reserve fixed 20% across all runs; drop/limit invariant and broad relationship passes until independent domain invariants exist; strengthen uncertainty to stochastic/ambiguous before further certification claims.
