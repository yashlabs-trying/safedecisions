# Token and Cost Analysis

## Aggregate (20 tasks)

| Metric | Qwen native | Qwen + sim | DeepSeek native | DeepSeek + sim |
|---|---:|---:|---:|---:|
| Prompt tokens | 16,645 | 17,264 | 11,756 | 14,018 |
| Completion tokens | 67 | 67 | 49,904 | 52,522 |
| Reasoning tokens | 0 | 0 | 49,820 | 52,429 |
| Total tokens | 16,712 | 17,331 | 61,660 | 66,540 |
| Tokens / success | 2,089 | 2,166 | 3,854 | 4,436 |
| Model calls | 67 | 67 | 43 | 48 |
| Native ops | 67 | 36 | 28 | 28 |
| Native ops / success | 8.4 | 4.5 | 1.75 | 1.87 |
| Wall time | 448 s | 403 s | 638 s | 643 s |
| Wall / success | 56 s | 50 s | 39.9 s | 42.9 s |
| List cost | $0 | $0 | $0.0317 | $0.0336 |
| Cash cost | $0 | $0 | $0 (Go allowance) | $0 (Go allowance) |
| Cost / success | $0 | $0 | $0.00198 | $0.00224 |

Total list-equivalent API usage for all 40 DeepSeek runs: **$0.0653**, within the $5
budget. Cash expenditure: **$0** because the provider billed through the Go allowance.
Local Qwen runs have no API cash cost; CPU/electricity is not monetized.

## Simulation overhead (DeepSeek)

| Delta | Value |
|---|---:|
| Prompt tokens | +19% |
| Completion/reasoning tokens | +5% |
| Total tokens | **+7.9%** |
| API list cost | +6% |
| Native operations | **0%** |
| Success | −1 task (16→15) |
| Wall time | +0.8% |

The verifier does not save tokens or native operations for the strong model; it adds
context and one safe abstention.

## Qwen simulation overhead

* Native ops 67→36 (−46%).
* Prompt tokens +3.7%; success unchanged (8/20).
* This is a waste/safety effect, not a success or token-saving effect.

## Targets

| Target | Result |
|---|---|
| ≥25% tokens saved per verified success | **not met** (sim +8% tokens) |
| ≥30% native operations reduced | **not met for DeepSeek** (0%); met for Qwen (−46%) |
| Meaningful agent success improvement | **not from simulation**; model upgrade gives +8 wins |
| API spend within budget | met ($0 cash, $0.065 list) |
| Zero false SAFE | met (0 observed) |
