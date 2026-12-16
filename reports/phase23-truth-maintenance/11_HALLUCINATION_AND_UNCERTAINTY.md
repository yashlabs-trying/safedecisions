# Hallucination and Uncertainty
- Explicit statuses: action rules SURVIVED/CONTRADICTED/INSUFFICIENT; certificates SUPPORTED scope/UNKNOWN via uncertainty; H/I per-action uncertain gate for unresolved hidden need; stale certificate fail-closed. No explicit OUT_OF_SCOPE/STALE per-prediction enum beyond reasons and certificate status; no probabilistic calibrated confidence.
- Budget500 results:
  - Historical: A hall6.03/FS1968/cov91.1; D 4.25/1401/coverage91.6; H/I 4.99/1493/83.2; D best.
  - Phase22-sealed: A7.47/2006/84.5; D5.22/1455/87.1; H/I5.62/1491/82.9.
  - Phase22-fresh: A12.87/3106/80.6; D10.72/2605/81.0; H/I9.13/2147/78.4–79.4 (I accuracy72.3/cov79.4/hall8.91).
  - Phase23 sealed23: A24.47/4160/88.3; D–G11.00/2258/85.5; H/I same but ambiguous flags; heldout D–I accuracy86.1, hall6.3 vs A14.8.
- Ambiguous environments zero-false-SAFE: **0/2 in all suites/configs at budget500** (H/I set uncertainty_reason but safe actions still emit wrong accepted; false-SAFE persists 97/98/35). Whole-model refusal0. Blanket refusal not credited; E/F/H/I coverage not zero.
- Targets: silent hallucination <2% not met (historical D4.25%, fresh D10.72%, sealed23 D11.0%); coverage85% met historical D/I, missing Phase22-fresh D80.6%/sealed23 D85.5? D coverage85.5 passes sealed23; fresh 80.6 fails; API <0.1%/90% far. Correct handling insufficient evidence target90% not met. Selective prediction per-action implemented but insufficient; uncertainty propagation/dependency calibration and stochasticity gate next.
