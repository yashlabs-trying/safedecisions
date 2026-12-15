# Test G — Transfer and Environmental Changes

## Positive transfer (activation mechanism across changed parameters/versions)

- Cases: 5; provisional accepts: 5.
- Observation reduction vs construction from scratch: median **10.5×**, mean **10.22×**.
- Transfer validation used adversarial probes (20 budget) against disposable environments; scope recorded, no universal equivalence.

## Negative and misleading transfer

- Cases: 15 across toggle, dependency, threshold, conditional and delayed targets.
- Rejected with counterexamples: **15/15 (100.0%)**.
- Unvalidated transferred model produced 205 wrong predictions; after validation, wrong transferred predictions admitted as trusted: **0**.
- Observation cost to reject: bounded probes (≤30 per case).

## Hidden actuator polarity after observable change

- **20/20 (100.0%)** detected after the observable change, latency 1 action; 0 false alarms before change.

## Drift correction without whole-world rebuild

- Cases: 6; detected: 6; repaired post-correction complete: **6/6**.
- Unaffected rules preserved in **6/6** cases.
- Revalidation needed 1–2 rounds; post-repair held-out accuracy 100% in all cases.
- Contradicted rules become stale/contradicted; dependent predictions become UNKNOWN; unaffected rules remain reusable.

## Scope caveat

Transfer experiments use synthetic activation mechanisms with controlled structural
variation. Frozen-suite cross-family transfer and arbitrary structural remapping were
not established; do not describe copied templates as general intelligence.
