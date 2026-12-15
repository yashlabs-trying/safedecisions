# Test D — Competing Hypotheses and Causal Discovery

## Manager

`phase17/hypotheses.py`: bounded candidates per target (12 default; 16 used in Test D
experiment with max 64 stored), canonical dedup, applicable conditions, supporting and
contradictory evidence ids, assumptions, dependencies, unresolved fields, version,
validation scope, contradiction pruning, agreement/disagreement prediction.

## Activation causal benchmark (24 cases)

| Category | Cases | True retained | Counterfactual emitted accuracy | Coverage | Wrong emitted | Single-baseline wrong live predictions |
|---|---:|---:|---:|---:|---:|---:|
| conditional_common_cause | 4 | 4 | 100.0% | 100.0% | 0 | 8 |
| delayed | 4 | 4 | 100.0% | 100.0% | 0 | 4 |
| outside_grammar | 4 | 0 | n/a (abstained) | 0.0% | 0 | 8 |
| resource_dependency | 4 | 4 | 100.0% | 100.0% | 0 | 6 |
| state_aliasing | 4 | 4 | 100.0% | 100.0% | 0 | 2 |
| threshold | 4 | 4 | 100.0% | 85.0% | 0 | 4 |

## Aggregate

- True in-grammar hypothesis retained: **20/20**; true elimination errors **0**.
- Counterfactual emitted accuracy: **100.0%** at 80.8% coverage (92/456 queries abstained, mostly outside grammar).
- Single-hypothesis baseline live prediction accuracy: 96.33% (32 wrong / 872 emitted).
- Outside grammar (4/4): manager emptied candidates and returned UNKNOWN (appropriate uncertainty). Residual weakness: before full elimination, remaining wrong candidates briefly agreed on 4 predictions; agreement among candidates is not proof of reality.
- Median probes per case: 40.0 (active disagreement selection vs fixed budget).

## Conclusion

Retaining multiple hypotheses measurably helped: zero emitted counterfactual errors for
in-grammar families, whereas single-hypothesis commit produced 32 wrong live predictions.
The manager should not be interpreted as complete causal discovery for arbitrary mechanisms.
