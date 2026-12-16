# Oracle Diagnostic Experiments (Separate from Normal Benchmark)
## Sample and interventions
Ten failed hidden-scope environments selected across mechanism kinds/levels from normal B100 results: counter_bonus v0, countdown v0, delayed_pulse v0, counter_gate v0, flag_counter v0, mod v0, coupled_counters v0, permissions v0, FSM v0, composed_cf v0. All oracle runs are separate and never enter benchmark scores. Script: `phase24/oracle_diagnostics.py`; raw: `raw/oracle_diagnostics.json` (~18.9 s).

Interventions implemented:
1. **Additional real-action budget** (E at 500 vs base E at 100): evidence-budget bottleneck.
2. **Full-state observation oracle** (E and C at 100): exposes hidden coordinates and their types/initial values and therefore dependency/state variables to the learner; covers hidden-state count/type/initial and dependency-visibility jointly (they are not separable in this black-box implementation).
3. **Full-state + synthesis grammar/structure oracle**: C on the full-state-exposed world; measures whether mathematical grammar/synthesis remains an obstruction after state representation is supplied. Exact structural rule injection was **not** implemented, so grammar/structure/dependencies are only jointly changed here; individual structure vs dependency-ordering intervention effects are **not isolated**.
4. **Correct role-guided experiment sequence oracle**: `OracleSequenceConstructor` overrides exploration using true role ordering to prioritize role-covering/repeated/boundary sequences (C and E); oracle schedule uses generator roles, not available to the normal learner.
5. **Correct reusable adapter oracle**: for kinds with a matching library family, injects a seeded pattern with true numeric parameters into persistent memory and runs H (supported kinds: counter_bonus, countdown, delayed_pulse, counter_gate, flag_counter, mod; unsupported kinds are N/A because no matching reusable adapter family exists).
6. **Exact reference mechanism ceiling**: white-box true world step, 100% accuracy by definition; theoretical upper bound only, not a learner result.
7. Interventions for "correct mathematical structure" and "correct dependencies" beyond full-state+synthesis were **not implemented**; this gap is reported rather than fabricating numbers.

## Results (sample n=10)
| Intervention | Mean accuracy % | Mean hallucination % | Strict1000 genuine | Complete80 | Notes |
|---|---:|---:|---:|---:|---|
| Base E B100 | 47.5 | 49.4 | 1/10 | 2/10 | Normal frozen result subset |
| Additional budget 500 | 60.3 | 32.5 | 4/10 | 5/10 | Evidence/budget helps; still incomplete |
| Full-state oracle E | 80.0 | 20.0 | latent strict flag N/A | 6/10 | No hidden latent needed when full state observed; accuracy/complete is meaningful metric |
| Full-state + C synthesis | 80.0 | 20.0 | latent strict flag N/A | 6/10 | Synthesis adds little beyond full-state exposure at B100 |
| Role-guided oracle experiment C | 37.6 | 57.9 | 0/10 | 2/10 | Oracle role ordering alone not sufficient |
| Role-guided oracle experiment E | 46.7 | 53.1 | 1/10 | 3/10 | Modest/no robust gain |
| Oracle adapter (supported n=6) | 49.7 | 25.4 | 1/10 of all | 3/10 | Countdown/mod/counter patterns not reliably solved |
| Exact white-box ceiling | 100.0 | 0.0 | 10/10 by definition | 10/10 | Not a learner result |

Per-environment oracle records (accuracy/hallucination/hypothesis/errors) are in `raw/oracle_diagnostics.json`; all cases remain separate from benchmark tables.

## Interpretation
- **Full-state exposure is the largest single diagnostic improvement** (mean accuracy 47.5→80.0; complete80 2→6/10), showing missing hidden-state representation is a major bottleneck. It still leaves 4/10 incomplete at 80 steps and ~20% hallucination, so residual rule-structure synthesis/validation failures remain even with full state visible.
- **More budget** (500) raises mean accuracy to 60.3% and complete80 to 5/10, confirming evidence limitation for some environments; it does not solve the hardest kinds (FSM/coupled counters/flag_counter/composed rules).
- Oracle experiment sequence and reusable adapter alone are weak; supplying correct representation/grammar jointly is much stronger than supplying an experiment schedule or a single prior. The narrowest remaining bottleneck is **representation coverage + sound rule/mechanism identification/validation**, not action budget alone or experiment selection alone.
