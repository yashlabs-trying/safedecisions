# Hallucination and Verification Audit

- V3 baseline qualified metrics: accepted accuracy 99.44% at 66.67% coverage, silent accepted error 0.56% on correlated trajectories. No new uncertainty improvement from research tracks.
- cvc5 can verify property/invariant violations in encoded transition models: corrupted resource model sat at all horizons 10/40/80/100/250/1000; correct resource model unsat at10, timeout at≥40 (naive unrolling), inductive invariant step unsat; SQLite UNIQUE model correct unsat through80, corrupted sat. This is model-property verification, **not** evidence the model matches reality. A formally verified wrong model remains wrong.
- RALib has no SafeDecisions uncertainty integration; native automata query learning does not produce calibrated predictions for V2.
- Stitch memory promotion used independent audit probes (25) and rejected negative-transfer candidates (50 parameterized,74 persistent); changed/reused mechanisms can still be stale; audit coverage not enough to claim <0.1% hallucination.
- No blanket-refusal or false-SAFE reproduction was fixed by these repositories. Phase17-Q findings (0/3000 via blanket refusal; validated-corrupted false SAFE) remain; no research track addresses them.
