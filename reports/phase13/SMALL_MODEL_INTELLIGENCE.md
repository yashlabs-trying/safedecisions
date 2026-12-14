# Paired local model results

The Phase 12 [Qwen2.5-1.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf) was retained for historical comparability. Weights and embedded tokenizer share revision 91cad51170dc346986eccefdc2dd33a9da36ead9 and SHA-256 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e. The CPU server was llama.cpp b13171, temperature zero, seed 17, one grammar-constrained number, five-token ceiling, no prompt cache. No training or extra reasoning. Each task was paired across eight arms in seeded shuffled order.

The 63 tasks cover seven adapters with nine parameterized tasks each. All ask which of three patch lengths achieves the highest legal revision. The maximum was public. One choice is one complete attempt. Thus first action correctness, first complete success and final success coincide. Incorrect counts include blocked choices. There were no retries or recovery opportunities. Each model arm made 63 calls and generated 126 tokens. C, D, E and F modeled 56/63 tasks (88.89%, Wilson 78.8–94.5%), with three alternatives each. Seven flagged requests had no simulator contract. They remained in every score. Each model arm solved 3/7 of those requests and each deterministic arm solved 7/7 (95% Wilson 64.6–100%).

| Arm | Success / 63 | 95% Wilson % | Incorrect | Blocked | Physical exploration | Simulated | Input tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| A Qwen |19|20.2–42.4|44|27|0|0|3601|
| B First-step check |21|23.0–45.6|42|26|0|0|3979|
| C Phase 11 native |25|28.5–52.0|38|19|0|168|4385|
| D Phase 12 active |25|28.5–52.0|38|19|402|168|4385|
| E Phase 13 on demand |25|28.5–52.0|38|19|145|168|4385|
| F Deterministic with simulation |63|94.3–100|0|0|145|168|0|
| P Public arithmetic |63|94.3–100|0|0|0|0|0|
| R Try every option |63|94.3–100|0|0|189|0|0|

C compiles the declared threshold through the existing native bridge. D learns it from observations. E verifies only requested prefixes. C, D and E produced identical prompts and choices on all 63 tasks. Compared to A, E gained 13 successes and lost seven, +9.52 percentage points, paired bootstrap 95% interval −4.76 to +23.81, exact two-sided McNemar p=0.263. B gained three and lost one. [Paired intervals](raw/agent_summary.json) resample tasks 10,000 times with seed 64. Repeated templates limit external validity.

The model never selected option zero in any of the five arms. The optimal option was zero on 20 tasks. With hints it selected index two 53 times. The hints distinguish feasibility, leaving the model to maximize length. The measured bottleneck is selection under this prompt and constrained interface. More expensive hints cannot distinguish the three methods here. We cannot separate positional preference, grammar and reasoning ability.

[Secondary repair replay](raw/repairs.jsonl) applied the same choices to Python behavior tests, staged dependency pairs, SQLite column migrations, config preservation, file promotion, socket health checks and database/file deployment. It agreed on 504/504 arm outcomes, with rejected options still blocked. The repeated scores are not independent trials. This check cost 2.91 additional seconds. Qwen was not asked to generate patches or diagnose arbitrary programs. No claim of general engineering intelligence or lasting improvement is warranted.

[Prompts and trials](raw/agents.jsonl) · [inference receipts](raw/agents_calls.jsonl) · [economics](COMPUTE_ECONOMICS.md)
