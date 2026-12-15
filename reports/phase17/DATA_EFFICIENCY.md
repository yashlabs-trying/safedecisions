# Test C — Minimum Data Requirements

Matched 12 frozen cases (2 per family) at nested action budgets 0, 1, 5, 10, 20, 50, 100.
Active = alphabet sweep + context-coverage/info-gain exploration + hypothesis disagreement + validation refinement.
Random = random state/action exploration with the same discovery/validation code.

## Learning curves

### Active (hybrid)

| Budget | Success % | Raw transition accuracy | Qualified acceptance coverage | Qualified accepted accuracy | Silent hallucination |
|---:|---:|---:|---:|---:|---:|
| 0 | 0.0% | 0.0% | 0.0% | n/a | 0.0% |
| 1 | 0.0% | 0.0% | 0.0% | n/a | 0.0% |
| 5 | 0.0% | 13.6% | 51.2% | 8.306188925081432 | 91.7% |
| 10 | 0.0% | 23.1% | 28.6% | 52.478134110787174 | 47.5% |
| 20 | 0.0% | 41.8% | 35.9% | 74.70997679814386 | 25.3% |
| 50 | 16.7% | 78.4% | 77.7% | 90.87982832618026 | 9.1% |
| 100 | 41.7% | 91.6% | 85.3% | 98.4375 | 1.6% |

### Random exploration

| Budget | Success % | Raw transition accuracy | Qualified acceptance coverage | Qualified accepted accuracy | Silent hallucination |
|---:|---:|---:|---:|---:|---:|
| 0 | 0.0% | 0.0% | 0.0% | n/a | 0.0% |
| 1 | 0.0% | 0.0% | 0.0% | n/a | 0.0% |
| 5 | 0.0% | 15.8% | 33.9% | 20.393120393120395 | 79.6% |
| 10 | 0.0% | 22.4% | 28.3% | 43.23529411764706 | 56.8% |
| 20 | 8.3% | 36.8% | 29.2% | 67.14285714285714 | 32.9% |
| 50 | 25.0% | 72.5% | 63.8% | 88.36601307189542 | 11.6% |
| 100 | 8.3% | 77.7% | 75.3% | 88.71681415929204 | 11.3% |

## Minimum observed data for thresholds at ≥80% acceptance coverage

| Strategy | 90% accepted accuracy | 95% | 99% |
|---|---:|---:|---:|
| active | 100 actions | 100 actions | >100 actions |
| random | not reached | not reached | not reached |

Active exploration reaches 90%/95% by budget 100 with 85.3% coverage and 1.6%
silent hallucination; random reaches neither at ≥80% coverage. 99% requires more than
100 actions (full construction used ~400 actions; validated exact models achieve 100%).

## Previous SafeDecisions reference (activation fixtures, not same suite)

- Budget 0/1: 19/24 verified, 50% effect accuracy, 8 hallucinated accepted effects.
- Budget 5: 23/24, 81.25%, 3 hallucinated.
- Budget 10–100: 24/24, 100% effect accuracy, 48 probe observations.
This shows the previous constructor's activation-fixture data efficiency was strong in
that narrow domain, while Phase 17 generalizes across six families and returns UNKNOWN
when under-validated instead of accepting false effects. Costs are not directly comparable
and are reported separately.
