# Hypothesis Evolution (Config F)
## Implemented
`mutate_hypothesis` changes parameters (cap, delay, mod, thresholds), changes latent initial values, adds reset/guards via parameter mutation, and composes a failing hypothesis with simple flag/counter/timer components. Mutations are generated only after candidate validation failure, capped at 36 attempts/environment; fitting/retention uses the same evidence and validation pipeline. Raw logs preserve parent, mutation description, fit status and whether added to candidate pool.

## Results (full fresh 100, budget 100)
- F mutation attempts: 235; fits added to pool: 144; E vs F: hidden discovery 5→6/75, strict1000 1→1, construction 31→32/100, accuracy 61.48→61.51%, coverage 92.52% both, hallucination 33.55→33.51%, false-SAFE 24,896→24,920. Four adopted mechanisms carried mutation/composition lineage (mostly initial-value overrides and compositions with simple components).
- In staged budgets E and F are nearly identical at 10–250; at 500 F/G/H/I degrade to 5/15 hidden, 9/20 construction, 58.6% coverage, 6 timeouts (vs E 6/15, 10/20, 4 timeouts) as mutation/composition overhead and validation failures accumulate.
- Hypothesis evolution does not solve the major failures: FSM transition tables, permissions/coupled counters, queue/delay compositions and wrong proxies still pass/fail validation in the same way. Failed discoveries are not strongly converted into useful subsequent knowledge; there is no measured gain over rebuilding candidates (E is comparable or better at high budget).

## Interpretation
Small local edits are real but insufficient; the search space of mathematical structures needs stronger structure learning and independent validation, not just more mutations. MDL/diversity scoring is not implemented beyond complexity ordering; no claims of MDL benefit are made.
