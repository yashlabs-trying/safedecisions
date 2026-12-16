# API V1 Readiness
## Ultimate API V1 targets vs best Phase23 evidence (budget500)
| Target | Best Phase23 result | Status |
|---|---|---|
| ≥80% unfamiliar construction in declared scope | Phase23 sealed23 D–I15/24=62.5%; heldout9/12=75%; Phase22-fresh D18/30=60%; historical D29/36=80.6% | **FAIL** fresh/overall; historical regression only pass |
| ≥95% strict80 on qualified | Phase22 sealed32 D22/32=68.8%; fresh D18/30=60%; sealed23 D-I15/24=62.5%; historical29/36=80.6% | **FAIL** |
| ≥99.95% individual transition accuracy | Historical D87.7%, sealed82.5%, fresh72.3%, sealed23 76.1%; conditional on successful models high (~99%+) but overall far | **FAIL** |
| <0.1% silent hallucination | Historical D4.25%, sealed5.22%, fresh10.72%, sealed23 11.0% | **FAIL** |
| ≥90% useful coverage | Historical D91.6%; Phase22-sealed D87.1%; fresh D81.0%; sealed23 D-I85.5%; threshold not met fresh/new | **FAIL** fresh; regression partly |
| 3× end-to-end economic improvement | Not demonstrated; D/A CPU comparable/variable, verification cost; memory savings not measured | **UNPROVEN** |
| No observed crashes | B–I zero KeyErrors; timeouts remain (regression D1/sealed23 etc; F/H/I1–4) | **FAIL** unhandled timeouts; crash-free KeyError pass |
| Demonstrated knowledge accumulation | Memory not integrated; no curriculum | **UNPROVEN** |
## Phase23 research targets
Fresh hidden discovery70%+: D15/26=57.7% Phase22-fresh; sealed23 D4/20=20% (target fail). Construction75%+: fail (60%/62.5%). Strict80 75%: fail. Strict1000 60%: Phase22-fresh D15/26=57.7% close but below; sealed23 D20% fail. Hall<2%: fail all (best4.25% historical). Coverage85%: historical/sealed23 D-I85.5 pass; fresh~81 fail. Negative transfer detection95%: unproven no memory. Invalid cert detection100% tested: H/I pass tested; other configs lack cert. Crashes0: KeyErrors B–I0, timeouts remain fail. Discovery interaction reduction2x: no. False SAFE safety cases0: ambiguous0/2/all suites fail (residual false-SAFE); no tested safety target pass.
- Confidence intervals/sample sizes: regression n36/32/30, sealed23 n24; width ~±15–20pp; insufficient to certify rare/high targets; observed failures deterministically refute pass claims. No API release; NO GO for production; CONDITIONAL GO only for continued research on D/continuous verification/cert/ledger + narrow proactive hidden problems.
