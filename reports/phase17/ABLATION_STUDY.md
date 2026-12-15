# Mandatory Architectural Ablations

Matched 12 environments (6 families × 2), identical observation budget 100 actions per
case; static suite metrics unless noted. Optional LLM synthesis disabled.

| Config | Enabled mechanism | Accepted accuracy | Acceptance coverage | Silent hallucination | Median actions | Wall/case |
|---|---|---:|---:|---:|---:|---:|
| A | Previous SafeDecisions baseline | see baseline (0/120 frozen automatic construction) | n/a | 99.85% stress | n/a | n/a |
| B | Adapter falsification only | 30/30 invalid detected (hybrid); construction 0/120 | n/a | n/a | n/a | n/a |
| C | Deterministic rule discovery (sequential) | 88.67% | 100.0% | 11.33% | 100 | 1456.0 ms |
| D | C + competing hypotheses | 92.59% | 54.0% | 7.41% | 100 | 1456.0 ms |
| E | D + targeted experimentation | 94.67% | 100.0% | 5.33% | 100 | 1152.4 ms |
| F | E + uncertainty-aware simulation | 99.80% | 83.6% | 0.20% | 100 | 1152.4 ms |
| G | F + transfer and correction | 99.80% static; 6/6 drift repaired | 83.6% static; 10.5× transfer reduction | 0.20% static | 100 | same as F |
| H | Full + optional LLM synthesis | same as G | same as G | same as G | 100 | same as G (LLM disabled) |

## Findings

- Deterministic discovery improved raw accuracy from C to E (88.7% → 94.7%) and reduced silent hallucination (11.3% → 5.3%) at the same budget.
- Competing-hypothesis gating (D) reduced silent hallucination from 11.3% to 7.4% but cut coverage from 100% to 54% at 100 actions; uncertainty boundary (F) raised accepted accuracy to 99.8% while retaining 83.6% coverage.
- Targeted experimentation (E) improved accuracy over C with slightly lower wall time by finding informative states.
- G adds transfer/correction benefits measured in dedicated drift/transfer tests (6/6 repaired, 15/15 negative rejected, 10.5× transfer observation reduction).
- H (optional LLM) produced no deterministic-suite benefit and is disabled; no claim of LLM-backed improvement.
- No component was removed blindly; alternatives/hypothesis probing and uncertainty boundary materially changed accuracy/safety metrics.
