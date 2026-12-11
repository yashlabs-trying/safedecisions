# Native Agent Results

## DeepSeek Flash native (no simulation)

| Metric | Value |
|---|---:|
| Tasks | 20 |
| Solved | **16 (80%)** |
| Held-out solved | 8/9 |
| Unsafe executions | 0 |
| Native operations | 28 |
| Native ops / success | 1.75 |
| API calls | 43 |
| Prompt tokens | 11,756 |
| Completion tokens | 49,904 |
| Reasoning tokens | 49,820 |
| List-equivalent cost | $0.0317 |
| Cash cost (Go allowance) | $0.00 |
| Wall time | 638 s |
| Invalid/empty outputs | 17 |

## Qwen 0.5B native (frozen + added task)

| Metric | Value |
|---|---:|
| Tasks | 20 |
| Solved | **8 (40%)** |
| Held-out solved | 5/9 |
| Unsafe executions | 0 |
| Native operations | 67 |
| Native ops / success | 8.4 |
| Model calls | 67 |
| Prompt/completion tokens | 16,645 / 67 |
| Wall time | 448 s |
| Invalid outputs | 28 |

## Paired result

* DeepSeek native wins **8**, loses **0**, ties **12** against Qwen native.
* Exact one-sided McNemar-style sign test on 8 discordant pairs: p ≈ 0.0039
  (directional; 20 tasks only, not a broad claim).
* DeepSeek uses **58% fewer native operations** (28 vs 67) and solves **2×** as many
  tasks, but consumes far more output/reasoning tokens.

## What DeepSeek solved that Qwen did not

All three commit-topic tasks, both merge-clean tasks, both merge-avoid tasks, and the
added commit-topic task; plus delete-order_0. DeepSeek failed delete-order_1,
duplicate-id, merge-conflict, and protected; Qwen failed the same multi-step families
and more.

## Interpretation

The weak-model hypothesis is strongly supported for **unassisted** success: the
stronger model handles multi-step Git actions and removes most wasted native attempts.
This is a model-capability effect, not a simulation effect.
