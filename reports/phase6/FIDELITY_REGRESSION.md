# Fidelity Regression

## Rerun

* 10,000 single-transition cases on the Phase 5 assignment state machine.
* Prediction vs native execution.
* 165 deliberate invalid-plan mutations.
* Same independent checker as Phase 5.

## Result

| Check | Phase 5 | Phase 6 |
|---|---:|---:|
| Cases | 10,000 | **10,000** |
| Mismatches | 0 | **0** |
| False SAFE | 0 | **0** |
| Mutations rejected | 165/165 | **165/165** |

No fidelity regression was observed. The optimized path does not change the native
transition or verifier; it only changes how a valid action sequence is found.

## Limits

* Assignment abstraction only; no SQLite/Git/filesystem/process transitions.
* Zero observed errors is not proof of zero possible errors.
* No confidence interval for unobserved error rates is claimed.
