# Hallucination and Coverage

## Budget-500 results

| Suite / Config | Coverage | Accuracy (all steps) | Silent hallucination | False-SAFE | False-SAFE % accepted | Zero-false-SAFE ambiguous | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| Historical A | 91.6% | 78.6% | 14.1% | 3,485 | — | 0/3 | frozen Phase21 |
| Historical B | 91.1% | 85.6% | 6.0% | 1,968 | — | 0/3 | bug fix |
| Historical C | 88.3% | 82.3% | 6.8% | 2,157 | — | 0/3 | verification |
| Historical D | 88.8% | 84.4% | 5.0% | 1,599 | — | 0/3 | adaptive |
| Historical E/F | **86.0%** | 81.6% | **5.15%** | **1,595** | — | 0/3 | cert/uncertainty |
| Sealed A | 87.1% | 73.5% | 15.7% | 3,363 | — | 0/2 | known regression |
| Sealed B | 84.5% | **78.2%** | **7.5%** | 2,006 | — | 0/2 | |
| Sealed D | 82.4% | 75.7% | 8.1% | 2,121 | — | 0/2 | |
| Sealed E/F | 69.9% | 63.2% | 9.5% | 2,115 | — | 0/2 | coverage loss |
| Fresh A | 81.3% | 64.3% | 21.0% | 4,460 | — | 0/2 | |
| Fresh B | 80.6% | **70.3%** | **12.87%** | 3,106 | — | 0/2 | best fresh |
| Fresh C | 75.0% | 64.6% | 13.86% | 3,117 | — | 0/2 | |
| Fresh D | 76.1% | 65.7% | 13.63% | 3,107 | — | 0/2 | |
| Fresh E/F | 64.4% | 55.7% | 13.55% | 2,620 | — | 0/2 | uncertainty abstain |

## Conditional accuracy vs overall

- Conditional on construction success: strict80 completion is 100% by construction definition; transition accuracy among successful models is very high (~99.7–100% historical; fresh raw records ~99.7%). This **must not** be reported as end-to-end success: overall strict80 is 26/36 historical (72.2%) and16/30 fresh (53.3%) best (B) at budget500.
- Conditional on emitted predictions: coverage × accuracy; historical E/F emitted accuracy = 81.6/86.0 ≈94.9%; fresh B emitted accuracy=70.3/80.6≈87.2%; hallucination exceeds targets.
- Blanket refusal: no config gets success credit via refusal; E/F coverage64–86%, not zero; B coverage ~80–91%.

## What changed vs Phase21 audit

- Bug fix B dramatically reduces historical hall14.1→6.0% and false-SAFE3,485→1,968 at same budget915; fresh 21.0→12.87.
- Rule/adaptive verification D improves historical hall to5.0 and coverage88.8; E/F adds certificate/uncertainty: historical coverage86.0/hall5.15, false-SAFE1,595—improved safety but not below2% target.
- On fresh, D/E verification does **not** reduce hallucination vs B (13.6–13.55 vs12.87) and E/F lower coverage due abstention; certification/uncertainty flag isn't enough to prevent wrong safe-action predictions.
- Ambiguous runs: E/F flag uncertainty on all 3/2/2, but base gate still emits non-uncertain actions that are wrong; zero-false-SAFE ambiguous remains0/3,0/2,0/2. Thus "correct handling of insufficient evidence" target90% is not met; uncertainty mechanism is early/partial.

## Target assessment

- Phase22 target silent hallucinations <2%: **not met** (historical best5.0–5.15%, fresh12.87–13.55%). 
- Useful coverage ≥85%: historical E/F86.0 pass, B/D pass; sealed E/F69.9 fail; fresh E/F64.4 fail, B80.6 fail; inconsistent.
- API V1 <0.1% hallucination/≥90% coverage: far; sample n30–36 cannot certify rare rates and observed rates directly fail; Wilson intervals wide.
- Residual hallucination sources on fresh: hidden counters/monotonic/novel composition missing latent/trigger/grammar; ambiguous stochastic; observed-rule boundary overfit; negative control over-abstention lowers coverage not hallucination.
