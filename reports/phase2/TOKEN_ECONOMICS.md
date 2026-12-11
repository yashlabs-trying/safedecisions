# Token Economics

## Model usage

The local model requires no paid API. Input/output tokens for the 19 tasks:

| Condition | Calls | Input | Output | Total | Tokens/success | vs A |
|---|---:|---:|---:|---:|---:|---:|
| A native | 63 | 15,605 | 63 | 15,668 | 1,959 | — |
| B guardrails | 66 | 16,542 | 66 | 16,608 | 2,373 | +6% |
| C verifier | 63 | 16,201 | 63 | 16,264 | 2,033 | +4% |
| D advisor | 63 | 22,319 | 63 | 22,382 | 2,798 | **+43%** |
| F planner | 0 | 0 | 0 | 0 | **0** | -100% |

Output tokens are 1 per decision (multiple-choice argmax). Input tokens dominate.
The model is loaded once (~20 s CPU); load is excluded from per-condition wall time
and would add ~2.5 s/success to A/C (8 successes) if charged to this suite.

## Interpretation

* The verifier does **not** save tokens (+4%) but saves native operations (-44%) at
  equal success. Token efficiency and execution efficiency are different axes.
* The advisor is token-expensive (+43%) with no success gain; **REMOVE**.
* Deterministic planning uses zero model tokens and has the best success. The 25%
  token-reduction target was **not** achieved for the verifier/advisor; only the
  planner (no model) achieves 100% reduction, which is not an LLM-agent improvement.
* Response size per decision is one index plus the prompt; no simulation traces are
  sent to the model.
* The weakest link is the model (0.5B), not the simulator output size.

## Honest conclusion

SafeDecisions cannot claim token savings on these tasks. It can claim fewer native
attempts for the verifier and much better outcomes/cost for deterministic planning.
A stronger local model is required to test whether useful token savings appear when
the model is competent enough to follow verified plans.
