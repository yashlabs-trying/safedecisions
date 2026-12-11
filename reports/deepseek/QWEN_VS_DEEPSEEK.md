# Qwen vs DeepSeek

All 20 tasks; same task definitions, environments, palettes, horizons, success
verifiers, and action-index interface. Qwen runs reuse the frozen Phase-2 harness;
the added 20th task was re-run on Qwen under the same harness.

## Aggregate

| Metric | Qwen native | Qwen + sim | DeepSeek native | DeepSeek + sim |
|---|---:|---:|---:|---:|
| Solved | 8/20 (40%) | 8/20 (40%) | **16/20 (80%)** | **15/20 (75%)** |
| Held-out solved | 5/9 | 5/9 | 8/9 | 7/9 |
| Native ops | 67 | 36 | 28 | 28 |
| API/model calls | 67 | 67 | 43 | 48 |
| Prompt tokens | 16,645 | 17,264 | 11,756 | 14,018 |
| Output/reasoning tokens | 67 | 67 | 49,904 / 49,820 | 52,522 / 52,429 |
| Wall time | 448 s | 403 s | 638 s | 643 s |
| Unsafe executed | 0 | 0 | 0 | 0 |
| Invalid outputs | 28 | 0 | 17 | 17 |
| Cash cost | $0 | $0 | $0 (allowance) | $0 (allowance) |
| List-equivalent cost | $0 | $0 | $0.0317 | $0.0336 |

## Paired comparisons (20 tasks)

| Comparison | Wins | Losses | Ties |
|---|---:|---:|---:|
| Qwen native vs DeepSeek native | 0 | **8** | 12 |
| Qwen sim vs DeepSeek sim | 0 | **7** | 13 |
| DeepSeek native vs DeepSeek sim | 2 | 1 | 17 |
| Qwen native vs Qwen sim | 0 | 0 | 20 |

## Interpretation

* **Model capability is the dominant factor**: DeepSeek wins 8 tasks and loses none
  against Qwen, with 58% fewer native operations.
* **Simulation does not add success for the strong model** (15 vs 16; net −1).
  It adds safety abstention on the unsupported trigger and loses one ordering task.
* **Simulation helps the weak model only in waste**: Qwen native operations fall 46%,
  but success is unchanged at 8/20.
* DeepSeek uses many more output/reasoning tokens and more wall time than Qwen; its
  advantage is decision quality and fewer native actions, not token efficiency.
* DeepSeek's 17 invalid/empty outputs per condition are an interface/model issue;
  a free-form tool-call interface may reduce them.

Small sample: 20 tasks, one run; the win/loss direction is clear (8–0, 7–0), but the
absolute rates are not a broad generalization.
