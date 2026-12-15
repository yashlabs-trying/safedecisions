# RALib Failure Atlas

## RQ-01 V2 hidden latent state not bridged
- Environments: V2 hidden_gate/resource/counter_effect/mode/delay (20).
- Expected: hidden behavior learned and compiled to Graph IR.
- Actual: no bridge execution; baseline remains 0/20. RALib has equality/inequality register theories, no arithmetic counter updates or structured output-vector alphabet. A mapping would need an abstraction function; inventing one per benchmark would be manual semantics.
- Failure class: insufficient observability/representation + missing integration. Fundamentally bridge/research work, not a RALib algorithm success.
- Next experiment: implement a generic finite abstraction and Java SUL bridge for hidden_mode/hidden_gate; measure held-out 80-step after Graph IR translation.

## RQ-02 Explicit finite counter blow-up
- Fixture: finiteCounter cap=4 (locations = counter states), input symbol with data.
- Actual: >600s and no answer, terminated.
- Root cause: explicit-state/refinement search; no arithmetic register update; equality-only theory cannot compactly represent counter arithmetic.
- Class: representational/computational. Add arithmetic theory or compact counter abstraction; not justified to embed full RALib.

## RQ-03 Harness query-count instrumentation absent
- Custom harness used SimulatorOracle and did not attach QueryStatistics; native test output time/RSS but not membership-query counts. Claim query efficiency NOT TESTED for custom hidden harness.
- Class: measurement gap, not algorithm failure.

## RQ-04 Owned-resource initial underfit
- Without an accepted distinguishing counterexample, SLLambda produced a one-state hypothesis; adding a CE (two different inputs) produced the expected 3-state register behavior.
- This shows RALib requires equivalence/counterexample provision; it has no automatic EQ oracle in this harness. Class: methodology/interface requirement.
