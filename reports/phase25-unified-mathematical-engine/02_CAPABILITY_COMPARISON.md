# Capability Comparison Matrix
Legend per capability (columns): R = can represent a supplied mechanism; E = can execute a supplied mechanism; P = can infer parameters; S = can automatically discover structure; V = can independently validate discovery. ✓ yes, ~ partial/bounded, ✗ no.
| Capability | Graph IR / Phase24 | Spatial IR | Proposed combined architecture |
|---|---|---|---|
| Discrete variables | R✓ E✓ P~ S✓ V~ | R✗ (core is scalar/ODE; Rapier rigid bodies) E✗ for discrete | R✓ E✓ P~ S✓ V~ |
| Continuous variables | R~ (real via exprs, no integrator) E~ | R✓ E✓ P✓ S✓(bounded) V~ | R✓ E✓ P✓ S✓(difference/ODE bridge) V~ |
| Integer variables | R✓ E✓ P✓ S✓ | R~ (f32/float in physics; Python float) E~ | R✓ E✓ P✓ S✓ V~ |
| Boolean conditions | R✓ E✓ P✓ S✓ | R✗/limited constraints | R✓ E✓ P✓ S✓ |
| Hidden numerical state | R✓(templates) E✓ P~ S~ V~ (low precision) | R~ (can model latent if supplied) E~ P~ S✗ auto induction V~ | R✓ E✓ P~ S~ (hybrid + residual flags) V~ |
| Finite-state machines | R✓ generic templates E✓ P~ S~ V~ (proxies) | R✗ (no discrete mode/FSM) | R~ generic FSM still unsupported; some mode templates |
| Conditional equations | R✓ E✓ P✓ S✓(conditional-affine) | R~ via feature terms; no arbitrary if/guards | R✓ E✓ P✓ S✓ |
| Coupled variables | R~ (pair families) E✓ P~ S~ V~ | R✓ polynomial/radial couplings E✓ P✓ S✓ V~ | R✓ E✓ P✓ S✓ V~ |
| Differential equations | R✗ E✗ (original Graph IR discrete) | R✓ E✓ P✓ S✓ V~ | R✓ E✓ P✓ S✓ V~ (delegated Spatial IR/compiled ODE) |
| Difference equations | R~ via discrete rules E✓ P✓ S✓ | R~ via weak/FD sparse regression E~ P✓ S✓ | R✓ E✓ P✓ S✓ V~ (implemented bridge) |
| Recurrence relations | R~ E✓ P✓ S~ | R✓ (ODE/difference) E✓ P✓ S✓ | R✓ E✓ P✓ S✓ V~ |
| Threshold mechanisms | R✓ E✓ P✓ S✓ | R~ polynomial feature proxies; no exact threshold guard S~ | R✓ E✓ P✓ S✓ V~ |
| Timers | R✓ delay_timer E✓ P✓ S~ V~ | R~ if time/age state supplied; no discrete countdown | R✓ E✓ P✓ S~ |
| Delayed effects | R~ delay templates E~ P~ S~ | R✗ general delay (supplied delay RHS only); discovery unsupported | R~ (symbolic delay templates; numerical delay unsupported) |
| Resource depletion | R✓ counters/caps E✓ P✓ S✓ | R✓ continuous resource ODEs E✓ P✓ S✓ | R✓ E✓ P✓ S✓ |
| Piecewise functions | R~ conditional-affine E✓ P✓ S✓ | R~ feature library has if-free polynomial/trig; constraints only | R~ symbolic piecewise; continuous event piecewise partial |
| Discontinuous events | R✓ discrete transitions E✓ P~ S✓ | R✓ event detection in Rust core E✓ P~ S✗ auto-event discovery | R~ hybrid events supplied; automatic discovery weak |
| Mathematical constraints | R~ invariant checks E✓ P~ S✗ | R✓ validation/dimensions/geometry E✓ P✗ S✗ | R✓ E✓ P~ S✗ |
| Multi-object relationships | R~ abstract state only E~ | R✓ Rapier bodies/joints/scenes E✓ P~ S~ | R✓ E✓ P~ S~ |
| Parameter inference | R✓ discrete coefficients via synthesis E✓ | R✓ sparse regression/weak-form E✓ | R✓ both discrete and difference/continuous |
| Initial-condition inference | R~ enumerated initial guesses E✓ | R~ integration starts from observed state; hidden initial not inferred | R~ partial; no general hidden-initial induction |
| Uncertainty representation | R✓ UNKNOWN/abstention/cert heuristic E✓ | R~ validation/refusal thresholds, no calibrated uncertainty | R~ selective UNKNOWN from symbolic side; no unified calibrated uncertainty |

## Separation of execution vs discovery
Spatial IR's **R✓/E✓/P✓** for continuous ODEs is real math execution/parameter estimation; its **S✓** is bounded sparse equation discovery for observed continuous states (not automatic hidden/ discrete mechanism discovery). Graph IR/Phase24 has genuine discrete **S✓** for template/guard/counter mechanisms but weak representation precision. The combined architecture adds a **real difference-equation sparse discovery bridge** using Spatial IR's feature library/STLSQ on black-box transitions and **generic hybrid held-state families**, but does not inherit full Rust ODE/event execution inside Phase24's strict evaluator; continuous benchmark results in Phase25 are difference-equation based and must not be read as general ODE engine performance. Both engines' validation is empirical/partial and can accept self-consistent wrong explanations (dual agreement on wrong models observed).
