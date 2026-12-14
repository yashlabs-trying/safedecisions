# Test I — Model Dependence, Computational Efficiency and Graph IR Translation

## 1. Provider/model dependence

- No paid API keys were available; inspected credentials/secret env names without exposing values. A Codex subscription auth file exists but was **not used** (subscription credential not an OpenAI API key; $0 API policy). Local Ollama models `qwen2.5-coder:1.5b` and `qwen2.5-coder:7b` were pulled and served locally through an experimental OpenAI-compatible shim (strips `logit_bias`, optional max_tokens=1400, hard global request cap 500, full call/token logging).
- WorldCoder itself assumes `OpenAI()` with `gpt-4`, tiktoken gpt-4 token IDs/logit-bias, and `gpt-4-turbo` fallback; it does not natively support local/subscription providers. Our shim is an experimental provider bridge, not upstream capability.
- Genuine local-LLM experiments (all stages) used `qwen2.5-coder:1.5b` primarily; `7b` model comparison subset is reported below (if present; raw `results/test_i_llm.json`). Because the 1.5B model is much weaker than the paper's GPT-4, construction failures are a **local-model/provider-budget limitation**, not a definitive statement about GPT-4 WorldCoder; deterministic/frozen-program findings are provider-independent.

| Model comparison run | id | ok | Train exact | Heldout coverage % | Heldout acc % | Calls | Tokens | Sec |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| qwen2.5-coder:7b | rq-000 | True | False | 55.00 | 0.00 | 2 | 4572 | 37.6 |

For reference, the same `rq-000` black-box prompt with `qwen2.5-coder:1.5b` produced 0% held-out coverage (0/60) at 6,495 tokens/31.3 s in the earlier concise run; 7B produced 55% coverage but 0% accepted accuracy at 4,572 tokens/37.6 s. Neither meets construction targets; local-model capability/budget is the limiting factor.

## 2. Measured LLM usage (all genuine local runs; $0)

| Metric | Value |
|---|---:|
| Global shim calls logged | 77 |
| Successful model calls | 77 |
| Prompt tokens | 106827 |
| Completion tokens | 63097 |
| Total tokens | 169924 |
| Mean call latency | 14.84 s |
| Paid API cost | $0.00 |
| Models | {'qwen2.5-coder:1.5b': 75, 'qwen2.5-coder:7b': 2} |

Note: earlier native reproduction runs used separate shim instances/logs (native `minigrid_minimal`: 6 calls / 17,900 tokens; `sokoban` no calls; second native run 0 new calls due upstream cache). Global shim count above covers the concise LLM suite; per-stage totals are in `results/test_a_llm_concise.json`, `test_b_llm.json`, `test_c_llm.json`, `test_d_llm.json`, `test_g_llm.json`, `test_i_llm.json` and per-run traces in `traces/llm_calls/`.

## 3. Deterministic overhead microbenchmarks (contended host; not isolated performance)

| Operation | Measurement |
|---|---:|
| WorldCoder `TransitEvaluator` on 12 experiences | 0.495 ms/eval |
| WorldCoder MCTS plan (30-node budget, depth 3) | 20.130 ms/plan |
| Sandboxed prediction of 100 queries (incl. subprocess spawn) | 1.197 s (ok=True) |
| Sandbox throughput | 83.6 transitions/s |
| Parent peak RSS / CPU user time | 206471168 bytes / 1.276 s |
| Child peak RSS / CPU user time | 206209024 bytes / 2.696 s |

- Per-rule LLM cost is high: one synthesis step makes 2 LLM calls (~2–6k tokens; local 1.5B 15–40 s depending on action space and output verbosity); refinement calls are doubled upstream (bug), and 50-step synthesis budgets can generate many calls. Deterministic scripts covering all 36 environments × tests ran in seconds/minutes with zero model tokens (except subprocess spawn overhead ~1 s per sandbox batch).
- Real-world probes: deterministic frozen tests required 0 further probes after data collection; reactive correction requires ≥1 contradictory observation; our deterministic re-probe of actuator polarity needed 3 observations; targeted threshold elimination needed 3 boundary observations.
- End-to-end cost per verified success: with local LLM in our bounded runs, **0 verified successes** on the 36-world construction subset (denominator zero; cost per success undefined/infinite); small causal worlds achieved a few correct programs (e.g., threshold, delayed) at ~2.8–4.2k tokens each and ~15–25 s, with no guarantee. Deterministic Graph IR execution costs zero LLM tokens per transition (SafeDecisions baseline ~2 µs/transition, 192k differential transitions zero mismatch).

## 4. Which operations require genuine language-model intelligence?

- **Genuine LM-useful (proposal only):** mapping unfamiliar natural-language task objectives/observations to candidate symbolic transition/reward programs; code synthesis/editing proposals; natural-language mission interpretation (with verification).
- **Do NOT require LM / deterministic alternatives cheaper and safer:**
  - transition execution, state updates, consistency checking, planning (BFS/UCS/A*/AALpy-style automata learning/search);
  - candidate evaluation, held-out/boundary testing, differential testing, invariant/property verification, regression checks;
  - counterexample generation (threshold boundaries, repeated/reordered/invalid actions, rare state combinations, delayed/dependency probes) — our proactive/validated extensions achieved this at zero tokens;
  - knowledge persistence/provenance/versioning, schema validation, sandbox execution; automata learning/active distinguishing experiments; constraint/ILP/SAT solving for finite rule synthesis.

## 5. Translation of WorldCoder Python to SafeDecisions Graph IR

Generated program AST audit over `traces/programs/**` (transit code; heuristic direct-subset test):

- Programs audited: **27**; parsed ok: **22**.
- Feature counts: `{"class": 1, "helper_functions": 15, "lambda": 1, "loops": 1, "parse_error": 5, "string_action_parsing": 3}`.
- Directly translatable under strict heuristic (parseable, no loops/try/lambda/classes/imports/comprehensions/string action parsing/dynamic dict subscripts/helper functions): **6** (22.22%).
- Conclusion: WorldCoder's free-form Python programs are **not** directly translatable to SafeDecisions Graph IR in general. Python is Turing-complete; generated code uses action-string parsing, dynamic string-keyed dict indexing, helper functions, variable-length branches and sometimes classes/loops. A mechanical AST translator would cover at most a small subset and would still need semantic validation/differential equivalence testing. Options: (a) constrain synthesis prompts to a typed DSL/Graph IR subset with deterministic compiler; (b) keep LLM output as an untrusted proposal and use deterministic tests/CEGIS to synthesize/verify an IR model; (c) maintain a code-execution sandbox but never use it for safety-critical planning (SafeDecisions zero-token engine remains the executor). No production integration was implemented.

## 6. Verdict

- Model dependence: **high** — WorldCoder assumes GPT-4-class code synthesis + OpenAI API; local 1.5B failed most construction; 7B subset (see raw) did not establish parity.
- Computational efficiency: **poor** relative to deterministic symbolic systems; LLM calls/tokens dominate; MCTS/evaluator Python overhead; upstream doubles refine calls and replays full experience history; no incremental compiled execution.
- Deterministic replacement potential: **high** for synthesis/verification/planning/counterexamples/persistence; preserve LLM only as offline untrusted hypothesis proposer.
- Graph IR translation: **not available**; requires typed DSL/lowering + independent validation.
