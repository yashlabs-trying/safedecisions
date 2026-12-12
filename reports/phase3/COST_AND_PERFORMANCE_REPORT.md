# Cost and Performance Report

## Fixed-adapter development baseline (20 tasks)

| Metric | DeepSeek native | DeepSeek verifier | Qwen native | Qwen verifier |
|---|---:|---:|---:|---:|
| Solved | **16/20** | 15/20 | 8/20 | 8/20 |
| Native ops | 40 | 29 | 67 | 36 |
| Model/API calls | 40 | 35 | 67 | 67 |
| Prompt tokens | 10,992 | 10,171 | 16,645 | 17,264 |
| Completion tokens | 34,832 | 34,427 | 67 | 67 |
| Reasoning tokens | 34,452 | 34,125 | 0 | 0 |
| List cost | $0.0224 | $0.0221 | $0 | $0 |
| Cash cost | $0 (allowance) | $0 | $0 | $0 |
| Wall | 826 s | 1,004 s | 448 s | 403 s |
| Invalid outputs | 6 | 0 | 28 | 0 |
| Verifier rejections | 0 | 6 | 0 | 31 |

The fixed adapter reduced empty/unparseable outputs from 17 to 6 (native) and 17 to 0
(verifier) on 19 tasks. Some provider empty-content failures remain and are recorded as
API errors.

## Sealed subset (10 tasks)

| Metric | DeepSeek native | DeepSeek verifier |
|---|---:|---:|
| Solved | 5/10 | 5/10 |
| Native ops | 19 | 9 |
| Tokens | 36,316 | 22,444 |
| List cost | $0.0196 | $0.0117 |
| Wall | 910 s | 771 s |
| API empty-content failures | 4 | 4 |

## Deterministic native search

* 30 sealed tasks in ~20 s wall (including compile/plan), **0 model tokens**.
* 34 native operations, 305 expanded states, 11,904 generated candidates.
* 22/30 solved; all 22 solvable tasks solved; 8 correct no-plan/UNKNOWN.

## Complete API usage

* Development fixed baseline + sealed subset list-equivalent cost: approximately
  **$0.076** total.
* Cash expenditure: **$0** under the OpenCode Go allowance; the $5 budget was not
  approached.
* No paid infrastructure or GPU was used.

## Cost per verified success (observed)

| Workload | Per success |
|---|---:|
| DeepSeek native (dev) | $0.00140 |
| DeepSeek verifier (dev) | $0.00147 |
| DeepSeek native (sealed 10) | $0.00391 (confounded by API errors) |
| DeepSeek verifier (sealed 10) | $0.00234 (confounded) |
| Native search | $0 model cost; CPU only |

## Token economics

* No 25% token reduction was achieved. DeepSeek reasoning consumes ~34k completion
  tokens on 20 dev tasks; the verifier does not reduce total tokens.
* Native search eliminates model tokens entirely on structured tasks, at the cost of
  requiring a goal/constraints translation step (not evaluated).
* The provider's empty-content instability inflates observed latency and depresses
  model success; it is an infrastructure tax, not a simulation result.
