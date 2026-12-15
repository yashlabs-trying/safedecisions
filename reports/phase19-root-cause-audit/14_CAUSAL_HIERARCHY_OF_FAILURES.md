# 14 — Causal Hierarchy of Failures

```
[1] Observation/exploration coverage
    - hidden variables absent from observable state; informative rare configurations not sampled
    - first-error state-action unobserved (0 evidence occurrences) for mod/coupled/entity/sqlite/threshold/delayed
    - persistent stale mechanism versions (trigger_rebind)
        |
        v
[2] Predictive-state representation (latent state)
    - visible tuple non-Markov; history k2/k4/k8 fails/timeouts
    - no latent variables or state estimators; 0/20 hidden; expose full state -> 15/20
    - visible informative -> contradictory UNKNOWN (detectability without recovery)
        |
        v
[3] Rule/hypothesis synthesis and selection
    - bounded expression grammar: informative mod/coupled -> UNKNOWN `no expression within bounded class`
    - spurious acceptance under sparse conflict evidence (hidden_counter 95% wrong; merchant spurious clause)
    - cvc5 cegis reaches 37%->97.75% mod accuracy with 1800 samples but <0.5% exact 5-rule set; synthesis not joint
    - cvc5 fallback silent (6/6 cvc5 failures -> fallback UNKNOWN)
        |
        v
[4] Model validity/certification and verification
    - metadata.validated self-attested; rule id/evidence/validation_scope stale after AST mutation
    - QualifiedSimulator model_safe conflated with reality_safe; no condition-coverage checks
    - RL admission trusts caller verifier/scope_trusted; wrong experiences enter training
        |
        v
[5] Long-horizon execution and error propagation
    - strict open-loop 57/120 complete80; resync does not restore; direct consequence fraction ~0
    - dynamic drift/version changes return UNKNOWN/fail
    - exact representable GraphIR executes 1000/1000: execution engine NOT causal for deterministic known rules
```

## Dependency answer

- Observe -> identify Markov state -> synthesize correct local rules -> certify/validate -> execute long horizon. Current failures at multiple stages; fixing simulation alone cannot repair upstream invalid rules. Verification failure is independent and can produce false SAFE even when upstream is nominally validated. Missing memory is not upstream for these sample failures; it is an efficiency/accumulation gap.
