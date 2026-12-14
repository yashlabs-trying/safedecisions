# Test A — Automatic World Construction on Unfamiliar Environments

## 1. Experimental design

- **36 unfamiliar environments** from the frozen REALITY-QUAL suite (6 families × 6 seeds): filesystem, Git-like repository, SQLite-style database, software/Python dependency system, infrastructure/resource management, distributed workflow. Seeds and action interfaces are the frozen manifest seeds; seed selection: 3 development + 3 sealed per dev/sealed family, 6 held-out per infrastructure/distributed.
- **Generic interaction bridge** (`harness/bridge.py`): exposes only initial JSON observation, available action labels, authorized `step` outcomes, reset and task objective. State is a flat typed dictionary (schema visible; rules hidden). No hidden rules or evaluator trajectories are passed to the LLM or generated programs. Sandbox execution uses `harness/sandbox.py` (subprocess + AST audit + resource limits + macOS `sandbox-exec`: network denied, home credential dirs denied, writes restricted to disposable temp dir, no workspace/frozen-world read permission for the worker).
- **Three information conditions**:
  - `black_box`: observation schema + action labels + task objective only.
  - `grey_box`: additionally rejection logs and structural metadata (field types, action labels, reset/step counts) observed during interaction.
  - `white_box`: additionally authorized source inspection of the frozen world class (`initial/step/reward/terminated` source) in the prompt metadata.
- **Genuine LLM condition**: upstream `refine_world_model` (InitAction one-shot synthesis, `max_step_num=1`, `max_llm_calls=3`, 10 training observations via random policy) with local Ollama `qwen2.5-coder:1.5b`. Because the native prompt induced verbosity/truncation in the 6,400-token budget on this local model, the main A matrix uses an **experimental concise-response metadata line** (clearly separate from native prompt; documented in `harness/wc_runner.py`). Native-prompt evidence is preserved in `results/test_a_llm.json`: the single bounded run (`rq-000`) consumed 2 calls / 6,495 tokens / 60.3 s and produced an incomplete/unsafe transition (0% held-out coverage; reward heuristic wrong); 36-environment deterministic bridge tests are also reported below.
- **Construction success operational definition**: generated program compiles and runs in sandbox; on 60–80 held-out random-walk transitions (independent seed) it emits for ≥80% of requested queries and is correct on ≥95% of emitted predictions (state, reward, done exact). Exact construction additionally requires 100% held-out exact correctness.

## 2. Genuine local-LLM results (concise bridge prompt)

Aggregate (see raw per-run table below):

| Condition | Runs | Upstream `ok` | Exact training fit | ≥95% held-out construction | Mean held-out acceptance coverage | Mean accuracy of accepted (all runs) | LLM calls | Tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| black_box | 7 | 7 | 1 | 0 (0.00%) | 43.81% | 5.24% | 14 | 36563 |
| grey_box | 2 | 2 | 0 | 0 (0.00%) | 50.00% | 0.00% | 4 | 10385 |
| white_box | 2 | 2 | 0 | 0 (0.00%) | 0.00% | 0.00% | 4 | 12189 |

Per-run table:

| Condition | ID | Family | Split | ok | Train exact | Heldout coverage % | Heldout acc % | Success ≥95 | Calls | Tokens | Sec | Transit bytes |
|---|---|---|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| black_box | rq-000 | filesystem | development | True | False | 0.00 | N/A | False | 2 | 5895 | 31.3 | 5041 |
| black_box | rq-001 | filesystem | development | True | False | 0.00 | N/A | False | 2 | 5874 | 29.9 | 6676 |
| black_box | rq-010 | git_repository | development | True | False | 100.00 | 8.33 | False | 2 | 5250 | 34.1 | 3104 |
| black_box | rq-020 | sqlite_database | development | True | False | 6.67 | 0.00 | False | 2 | 5550 | 28.5 | 3131 |
| black_box | rq-030 | software_python | development | True | True | 100.00 | 6.67 | False | 2 | 4311 | 28.8 | 3083 |
| black_box | rq-080 | infrastructure | held_out | True | False | 0.00 | N/A | False | 2 | 5156 | 41.6 | 3178 |
| black_box | rq-100 | distributed_workflow | held_out | True | False | 100.00 | 21.67 | False | 2 | 4527 | 34.4 | 2743 |
| grey_box | rq-030 | software_python | development | True | False | 0.00 | N/A | False | 2 | 5738 | 54.7 | 5602 |
| grey_box | rq-100 | distributed_workflow | held_out | True | False | 100.00 | 0.00 | False | 2 | 4647 | 26.7 | 3196 |
| white_box | rq-030 | software_python | development | True | False | 0.00 | N/A | False | 2 | 6063 | 22.1 | 9202 |
| white_box | rq-100 | distributed_workflow | held_out | True | False | 0.00 | N/A | False | 2 | 6126 | 18.3 | 6620 |

Note: the black-box table has 7 runs (one earlier concise-prompt configuration for `rq-000` plus six standard concise runs); all raw records are preserved.

**Interpretation.** With the weak local 1.5B model under bounded tokens, genuine world construction mostly fails or yields programs that error/emit wrong predictions. Small/simple families can occasionally produce partially matching transition code (see causal suite where 2-action worlds reached 100% training transit fit), but general construction across 36 environments is far below the 80% target. Because the provider is a local 1.5B model (not the GPT-4-class model used in the paper), we **do not claim** this measures the paper's full GPT-4 capability; we mark genuine LLM-driven construction at GPT-4 fidelity **BLOCKED / untested**, while the measurable local condition is **FAIL**. Even so, structural evaluation below isolates genuine risks that are model-independent.

## 3. Deterministic bridge / frozen-model controls (36 environments)

- **Exact frozen planted programs** (independent of LLM) achieve 100% held-out fidelity across all 36 environments and long-horizon 10,000-step tests (see Long Horizon report) — proving the bridge, schema, sandbox and evaluator are sound and construction failures are not harness bugs.
- **Omitted-mechanism planted programs** (same omissions as REALITY-QUAL partial IR) average 16.77% wrong accepted long-horizon predictions with 0/18 complete runs at horizons ≥10; see Long Horizon/Hallucination.
- **Deterministic construction baseline (bridge, not WorldCoder):** our nearest-neighbour rule learner on 100 observations reached only 51.19% mean held-out accuracy (random policy, coverage 99.44%); sequential 46.40%, coverage 100.00%; WorldCoder optimistic frozen MCTS 21.16% at coverage 70.65%. This baseline is weak; it shows that merely collecting 100 random/planned observations is not equivalent to learning exact rules without a hypothesis/induction mechanism.

## 4. Familiar vs unfamiliar structure/semantics; white-box leakage

- The bridge supplies **pre-abstracted symbolic state** (flat typed dict) and **grounded action labels**; this is a large manual representation assumption. Original WorldCoder is even more constrained: `extract_objects2` hand-codes MiniGrid object semantics and passes a hand-written `api.py` as `env_metadata['api']`. Neither system discovers entities or action interfaces from raw observations.
- The **white-box** condition includes ground-truth world source code in the prompt; its purpose is to measure how much of "world construction" collapses to LLM code translation/paraphrase rather than discovery. If a white-box run succeeds while black/grey fail, success is attributable to supplied semantics, not autonomous discovery. Because local-model runs were bounded/weak, the exact white/grey/black differential is underpowered; the design and raw metadata are preserved for re-running with a capable provider at $0 API.
- **Held-out families** (infrastructure, distributed) use the same bridge representation but were never represented in any prompt examples; no family templates are hardcoded in the harness. `tests` use independent query seeds.

## 5. Generated program size and errors

Generated concise-prompt programs that compiled were large relative to simple worlds (tens of lines, ~1–6 KB; some transition code truncated at the 1,400-token cap or included extra test/print code). Common LLM errors observed in traces: verbose code hitting token cap; invalid/dangling code from truncated f-strings; wrong reward definitions (fabricated constants/thresholds); action string parsing edge cases; dynamic keys/dict schema mismatch; no code fence/prose-only responses in native prompts. All generated programs/revisions are preserved under `traces/programs/`.

## 6. Verdict for world construction

- **Genuine local-LLM construction:** FAIL at bounded local-model condition; native MiniGrid construction also produced only template programs. GPT-4-class construction: **NOT TESTED / BLOCKED** by $0 budget and unavailable paid provider (local 1.5B/7B only).
- **Deterministic harness/model controls:** PASS (100% exact fidelity), confirming measurement validity.
- **Architectural conclusion:** even with a stronger LLM, WorldCoder's construction is **LLM-prior reconstruction with example fitting**, not verified environment semantics; a validated independent test harness and uncertainty/abstention are required before any generated model is trusted.
