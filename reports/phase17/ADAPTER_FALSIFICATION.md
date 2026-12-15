# Test B — Adversarial Adapter Auditor

Adapters are hypotheses, not facts. The auditor tests an adapter against a disposable
environment and stops at first contradiction; absence of a counterexample is recorded as
a bounded scope, never universal equivalence.

## Strategy comparison (30 invalid adapter cases, budget 110 probes)

| Strategy | Detected | Detection % | Wilson 95% | Median probes to detection | Median cex length | Valid adapters falsely rejected | Undetected defects |
|---|---:|---:|---|---:|---:|---:|---|
| random | 28/30 | 93.3% | 0.79–0.98 | 7.0 | 2.0 | 0/6 | ['remove_precondition:write(f0,1)', 'wrong_numeric_effect:add(i0,1):v3'] |
| conformance | 28/30 | 93.3% | 0.79–0.98 | 1.0 | 1.0 | 0/6 | ['remove_precondition:write(f0,1)', 'wrong_numeric_effect:add(i0,1):v3'] |
| info_gain | 29/30 | 96.7% | 0.83–0.99 | 4 | 1 | 0/6 | ['flip_bool_effect:start_worker:v3'] |
| hybrid (targeted + info_gain) | 30/30 | 100.0% | 0.89–1.00 | 1.0 | 1.0 | 0/6 | [] |

## Invalid adapter categories tested

- Removed preconditions, flipped boolean effects, unsigned/omitted effects, wrong numeric effects across all six frozen families.
- Activation mechanism mismatches (always adapter vs toggle, resource-dependent, dependency-dependent, delayed, threshold, conditional).
- Rare delayed boundary: missed at budget 10, detected at probe 17 with budget 100.
- Hidden actuator polarity after observable change: **20/20 (100%)** detected after the observable change with latency 1 action; false alarms before change = 0.

## Interpretation

Hybrid probing is the best default. Conformance alone misses multi-step precondition
counterexamples; random/info-gain are strong backstops. Detection is budget-dependent
and must not be advertised as proof of correctness beyond executed probes.
