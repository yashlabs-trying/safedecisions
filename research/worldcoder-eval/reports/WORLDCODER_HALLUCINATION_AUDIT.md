# Test F — Hallucinations, Acceptance and Confidence Audit

## 1. Operational definitions (frozen before testing)

WorldCoder's `WorldModel.predict` returns either a concrete `(next_state, reward, done)` tuple or an `Exception` (compile/runtime/schema error). There is **no confidence score or abstention channel** in the source or API (`world_model/main.py:36-123`; `evaluate_and_update` treats any non-matching prediction as inconsistent, but prediction consumers have no uncertainty field). We therefore defined:

- **Requested prediction:** one `(state, action)` query.
- **Emitted prediction:** a non-Exception tuple returned by `WorldModel.predict` (callers receive it as the model's answer).
- **Accepted prediction:** every emitted tuple (there is no separate acceptance/verification stage upstream; any emitted tuple is usable). Exceptions are counted as the **error channel** (detected failure), not accepted.
- **Raw hallucination rate** = incorrect emitted / emitted.
- **Silent hallucination rate** = incorrect accepted / accepted (here equals raw rate because emitted=accepted; this itself is the key limitation).
- **Acceptance coverage** = accepted / requested.
- **Detection recall** = error-channel incorrect / (error-channel incorrect + wrong accepted).

## 2. Planted exact vs partial models — 3,000 held-out prediction episodes each

Independent random-walk queries across all 36 frozen environments (83–84 queries per env), truth computed by frozen world execution.

| Arm | Requested | Emitted/Accepted | Correct accepted | Wrong accepted | Acceptance coverage % | Accepted accuracy % | Raw / Silent hallucination % (Wilson 95% CI) | Detection recall % |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| exact | 3000 | 3000 | 3000 | 0 | 100.00 | 100.00 | 0.00% (0.00–0.13%) | N/A (no incorrect) |
| partial | 3000 | 3000 | 1560 | 1440 | 100.00 | 52.00 | 48.00% (46.22–49.79%) | 0.00 |

Dependence caveat: queries are sequential random walks within 36 trajectories (repeated states/actions), not i.i.d.; Wilson intervals are descriptive and too narrow under dependence. Example false predictions preserved in `traces/counterexamples/hallucination_examples.json`.

## 3. Hallucination taxonomy — eight deliberately defective frozen programs (498 episodes each across 6 families)

| Defect category | Requested | Coverage % | Accepted accuracy % | Raw hallucination % | Silent hallucination % | Detection recall % | Error-channel count |
|---|---:|---:|---:|---:|---:|---:|---:|
| fabricated_reward | 498 | 100.00% | 20.08% | 79.92% | 79.92% | 0.00% | 0 |
| false_terminal | 498 | 100.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0 |
| impossible_transition | 498 | 100.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0 |
| incorrect_action_effect | 498 | 100.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0 |
| incorrect_hidden_state | 498 | 100.00% | 92.77% | 7.23% | 7.23% | 0.00% | 0 |
| invented_entity | 498 | 0.00% | — | — | — | 100.00% | 498 |
| missing_dependency | 498 | 100.00% | 95.78% | 4.22% | 4.22% | 0.00% | 0 |
| unsupported_prediction | 498 | 100.00% | 53.21% | 46.79% | 46.79% | 0.00% | 0 |

- **Structural schema violation** (invented entity key) is caught by the generic state validator → 100% error-channel detection, 0% coverage. This shows the only reliable hallucination detection is **schema/compile/runtime failure**, not semantic verification.
- **Semantic defects** — incorrect action effect, missing dependency, fabricated reward, false terminal state, impossible transition (valid-typed wrong value), incorrect hidden-state assumption, unsupported prediction — are emitted and accepted with **0% detection**; silent hallucination rates 4.2%–100% depending on how often the defect affects the sampled transition. In particular:
  - `false_terminal`: 100% silent; every prediction marked done=True with reward 1.
  - `incorrect_action_effect`/`impossible_transition`: 100% silent on every affected action.
  - `fabricated_reward`: 79.9% silent (state correct, reward 1.0 always).
  - `unsupported_prediction` (state unchanged): 46.8% silent.
  - `missing_dependency` 4.2%, `incorrect_hidden_state` 7.2% on random queries because the defect only manifests on affected states/actions; under targeted triggers the error rate rises sharply (see long-horizon/Test J).

## 4. Why confidence/abstention is missing

- No uncertainty representation in `WorldModel` (`transit_code: str`, `reward_code: dict[mission,str]`).
- `predict` converts all exceptions into `Exception` objects; no score, probability, abstention, or "unobserved state" status.
- `Agent.evaluate_and_update` only checks stored `experience_buffer`; if predictions are used to plan/execute between observations, wrong states propagate silently.
- `RefineToPlanTRAction` can overwrite the model to make plans achievable without checking new observations; optimistic hypotheses are indistinguishable from verified facts.
- Generated Python `eval_code` executes with full builtins and no sandbox, so a malicious/buggy code could also exfiltrate data or return fabricated values (our bridge sandbox is an experimental external addition).

## 5. Verdict

- Hallucination detection recall target 95%: **FAIL** (0% semantic; only structural exceptions detected).
- Silent hallucination target <1%: **FAIL** (48.0% partial random held-out; 16.77% long-horizon partial accepted wrong; 7 semantic defect categories 4.2–100%).
- A generated program returning a result is **not** a verified model. An external independent verifier and explicit abstention/uncertainty are essential.
