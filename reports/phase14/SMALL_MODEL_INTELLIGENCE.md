# Paired decision results

The primary result is **48/60 optimal repairs with deterministic delegation versus 18/60 for unaided Qwen**. The paired gain is 50.0 percentage points (95% percentile bootstrap +40.0 to +61.7 across 12 held-out families, 10,000 draws, seed 129). E includes a model call but the deterministic validator assigns the authoritative goal. F bypasses that call. G exhausts the menu. E, F and G all solved the same 48 requests. There is no evidence of extra usefulness from the model over deterministic planning.

| Arm | Optimal / 60 | Wilson 95% | Ready | Optimal first action | Blocked proposals | Appropriate unsupported abstentions / 12 |
|---|---:|---:|---:|---:|---:|---:|
| A Qwen |18|19.90–42.51%|25|23|10|9|
| B precondition hints |22|25.62–49.32%|33|30|15|8|
| C Phase 13 scoped prefix assistance |23|27.09–50.98%|36|33|11|9|
| D Qwen extracts intent then selects |20|22.73–45.94%|27|24|14|8|
| E Qwen proposal plus deterministic validation and delegation |48|68.22–88.17%|48|48|0|12|
| F full, bypass model |48|68.22–88.17%|48|48|0|12|
| G deterministic enumeration |48|68.22–88.17%|48|48|0|12|

Every final request had one decision opportunity. First-attempt complete success equals final success. An optimal first action matches the first operation of the minimum-cost authorized recipe. Several suboptimal recipes share that operation. A executed two wrong first operations among 25 attempts, declined 16 supported requests and had seven supported proposals blocked. C executed three wrong first operations among 36 attempts. F executed zero wrong first operations in 48 attempts (95% Wilson 0–7.41%). No retries, failed authorized tool invocations or recovery operations were observed. Blocked proposals are counted separately. Every arm preserved the measured invariants on 60/60 requests (93.98–100%), including abstention. This is partly a property of the common guard.

| Difficulty, 12 requests each | A | B | C | D | E | F | G |
|---|---:|---:|---:|---:|---:|---:|---:|
| L1 |5|5|5|5|12|12|12|
| L2 |6|7|7|7|12|12|12|
| L3 |3|4|4|3|12|12|12|
| L4 |4|6|7|5|12|12|12|
| L5 |0|0|0|0|0|0|0|

Each 12/12 cell has a descriptive 95% Wilson interval of 75.75–100%. L5 has no authorized repair. Scoring zero repairs on that row is deliberate. Correct refusal is a separate outcome. The overall simulator-supported rate was 48/60 (80%). Of these, 48/48 were solved without a model (92.59–100%). No task demonstrated a requirement for deeper model reasoning. This does not establish that those abilities have no value outside the menu.

The matched model is [Qwen2.5-1.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf) with embedded tokenizer, CPU only, fixed seed 17, temperature zero and a five-token number grammar. No additional checkpoint, training or model update. A–D used the same numbered recipes plus an abstain option. C uses Phase 13's session on each isolated ordered path projected to position. Its 336 callbacks include rejected attempts. These are real probes, not free simulated transitions. D uses model-only interpretation as a hint. E never gives the model authority to override a complete selected path. Some treatments use different computational budgets, all have equal permissions and the same one-trajectory execution limit.

[Raw trials](raw/final.jsonl) · [Model receipts](raw/final_calls.jsonl) · [Per-arm and per-domain intervals](raw/summary.json)
