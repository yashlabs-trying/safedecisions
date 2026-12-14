# WorldCoder Failure Atlas

Every entry records a measured or source-confirmed failure from the independent evaluation. Commands assume cwd `research/worldcoder-eval`.

## WC-F01 — Documented sokoban CLI command fails; single-domain implementation

| Field | Record |
|---|---|
| **ID** | WC-F01 |
| **Environment / seed** | Native CLI `--env sokoban --seed 0 --max_llm_requests 1 --episodes 1 --length 1 --no_curri` (run `experiments/native_repro.py`) |
| **Reproduction** | `python experiments/native_repro.py`; or `PYTHONPATH=upstream/WorldCoder python -m worldcoder.learn --env sokoban --seed 0 ...` |
| **Expected** | Documented experiment runs or clearly rejects unsupported env |
| **Actual** | rc=1, `NotImplementedError` at `worldcoder/envs/__init__.py:24` (`get_env_args` default branch); `ENV_CLASS` contains only `'minigrid'` (`envs/__init__.py:8-10`) |
| **First divergence** | CLI argument/env resolution before any agent step |
| **Generated program** | None |
| **Counterexample** | `traces/native_repro/sokoban_cli_stderr.txt` |
| **Source functions** | `worldcoder/envs/__init__.py:17-37`; README install/run instructions |
| **Root cause** | Confirmed: README/benchmark claim not matched by code; only MiniGrid adapter implemented |
| **Severity** | Medium (usability/reproducibility) |
| **Downstream** | Any claim of reproducing paper's Sokoban experiments; unfamiliar environment support requires writing new env classes |
| **Minimal correction** | Document `--env minigrid` only or add explicit environment registry/error and a sokoban adapter with tests |

## WC-F02 — Official requirements install fails; hard-coded GPT-4 provider assumptions

| Field | Record |
|---|---|
| **ID** | WC-F02 |
| **Environment** | Fresh isolated Python 3.11.17 venv on macOS arm64 |
| **Reproduction** | `pip install -r upstream/WorldCoder/requirements.txt` (`traces/setup/pip_full_requirements.log`) |
| **Expected** | Documented installation succeeds and WorldCoder runs with available providers |
| **Actual** | Fails building `visdom==0.2.4` (`ModuleNotFoundError: No module named 'pkg_resources'` in build backend). Core deps installed manually after pinning `httpx==0.27.0`/`httpcore==1.0.5` (newer httpx broke `OpenAI()` with unexpected `proxies`). `llm_utils.py` hardcodes `OpenAI()` default `gpt-4`, `temperature=1.0`, tiktoken gpt-4 token IDs, `logit_bias` token IDs from `avoid_words.json`, and `refine_transit.py:46` switches model to `'gpt-4-turbo'`; no base_url/provider abstraction; transform `_action` has `# TODO: handle Error and Retry` (line 111) and crashes on 429 |
| **First divergence** | Dependency build and first `LLM()` instantiation |
| **Generated program** | N/A |
| **Counterexample** | `/tmp/wc_pip_install.log`, native shim 429 traceback in `traces/native_repro/minigrid_minimal_stderr.txt` |
| **Source functions** | `agent/synthesizer/llm_utils.py:31-115`, `utils/synthesizer/utils.py:227-254`, `refine_transit.py:44-47` |
| **Root cause** | Confirmed: outdated requirements + cloud-provider hardcoding; no graceful provider/error handling |
| **Severity** | High for $0/local reproducibility |
| **Downstream** | Local/open-weight operation requires an external shim that strips `logit_bias`; GPT-4 token logit-bias has no effect on local models; 429/API errors crash runs |
| **Minimal correction** | Pin working requirements (or lock file), make provider/base_url/model/tokenizer configurable, remove GPT-4-specific logit_bias/tiktoken assumptions, add retry/backoff and request-budget enforcement inside LLM calls |

## WC-F03 — Native MiniGrid bounded run produced no executable world model; local model verbosity/truncation

| Field | Record |
|---|---|
| **ID** | WC-F03 |
| **Environment / seed** | Native `MiniGrid-Empty-5x5-v0`, seed 0, hard cap 6 LLM requests, max_tokens 1400 (`experiments/native_repro.py`) |
| **Reproduction** | `python experiments/native_repro.py` |
| **Expected** | At least initial transition/reward code compiled and matched some experiences |
| **Actual** | Pipeline executed: 5 learn steps, 6 `Evaluating code using experiences`, 3 world-model dumps, 2 planning attempts; every saved `transit.py` remained `raise NotImplementedError`; first reply prose-only (264 completion tokens) had no code fence; run rc=1 after 429 rate-limit from hard cap; second run used upstream SQLite cache (0 new calls) |
| **First divergence** | `init_transit` call 1: LLM reply contained no code block → `extract_code_blocks` returned empty → template left |
| **Generated program** | `traces/native_repro/minigrid_minimal/world_models/*/transit.py` (template) |
| **Counterexample** | `traces/native_repro/minigrid_minimal/log.txt` line 121 machine reply prose only; `transit.py` |
| **Source functions** | `init_transit.py:43-64`, `synthesizer.py:137-176`, `agent/synthesizer/utils.py:extract_code_blocks`, `llm_utils.py:104-115` |
| **Root cause** | Confirmed: local 1.5B model failure to follow code-only contract + prompt verbosity/truncation; upstream lacks validation of extraction before evaluating/saving; no retry/parse fallback; max_llm_requests checked only at outer loop |
| **Severity** | High (model/provider dependency) |
| **Downstream** | Native reproduction with local model failed; paper's GPT-4 result unverified locally; prompt/budget control needed |
| **Minimal correction** | Enforce code-block extraction/validation before evaluation; fail fast with informative error; retry/repair prompts; enforce total synthesis request budget inside LLM wrapper; support model-specific concise prompts |

## WC-F04 — LLM-generated transitions are arbitrary unsandboxed Python executed in-process

| Field | Record |
|---|---|
| **ID** | WC-F04 |
| **Environment** | Source audit + bridge generated-program tests (all LLM runs) |
| **Reproduction** | Inspect `worldcoder/utils/eval_code.py:52-73`; run synthetic code accessing files/env/network in upstream `eval_code` |
| **Expected** | Generated code confined to disposable resource-limited sandbox without secrets/unrelated files |
| **Actual** | `exec(line, exec_globals)` with full builtins in the same process; only stdout/stderr/stdin redirected and 3 s `SIGALRM` timer (catchable); no filesystem/network/process/memory isolation; `WorldModel._get_funcs` also `eval_code(s)` arbitrary transit/reward code during evaluation/predict; `load()` uses `dill.load` arbitrary pickle |
| **First divergence** | Any generated program containing `open(...)`, `os.environ`, `import`, infinite/caught loop, etc. |
| **Generated program** | Our sandbox rejects `import os`/`open(...)` via AST and OS sandbox; upstream has no such layer |
| **Counterexample** | `harness/sandbox.py` audit tests; source lines above |
| **Source functions** | `utils/eval_code.py:eval_code`, `agent/world_model/main.py:_get_funcs`, `WorldModel.load` |
| **Root cause** | Confirmed: design relies on prompt instruction "Do not import..." (`bridge` only) and advisory 3s exec; no isolation |
| **Severity** | Critical security if running untrusted LLM output or third-party models/checkpoints |
| **Downstream** | Credential/file exfiltration, DoS (infinite loops, memory), arbitrary code execution during evaluation and planning |
| **Minimal correction** | Execute transition/reward code in a separate process with resource limits and OS sandbox/container, no network, read-only empty filesystem, no builtins/imports/I/O; AST/schema validation; safe JSON model serialization instead of pickle |

## WC-F05 — Semantic world-model errors are silently accepted; no uncertainty/abstention/competing hypotheses

| Field | Record |
|---|---|
| **ID** | WC-F05 |
| **Environment** | Test F, 3,000 exact + 3,000 partial held-out episodes; 8 defect categories × 498 episodes; Test E partial 18 runs ×10k |
| **Reproduction** | `python experiments/test_f_hallucination.py`; `python experiments/test_e_long_horizon.py` |
| **Expected** | Model reports uncertainty / abstains when evidence is incomplete; competing explanations remain explicit |
| **Actual** | Every non-Exception tuple is accepted; partial silent hallucination 48.0% (1,440/3,000); long-horizon partial wrong accepted 16.77% (30,180/180,000); semantic defect categories 0% detection (silent 4.2–100%); one world model returned, ties randomly chosen (`synthesizer.py:743`); no confidence field anywhere |
| **First divergence** | First unmodeled transition / semantic defect; accepted without flag |
| **Generated program** | `traces/counterexamples/hallucination_examples.json`, `traces/counterexamples/long_horizon_first_errors.json` |
| **Counterexample** | Partial FS: write after chmod_ro increments size/reward instead of no-op (first error step 3) |
| **Source functions** | `world_model/main.py:36-123`; `agent.py:136-158`; `synthesizer.py:742-745` |
| **Root cause** | Confirmed: architecture has one deterministic program and no uncertainty/validation layer |
| **Severity** | Critical for predictions/planning/RL |
| **Downstream** | Silent wrong predictions, false SAFE-like plans, corrupted RL corpus |
| **Minimal correction** | Represent hypothesis sets/confidence/abstention; require out-of-sample validation and explicit UNSAFE/UNKNOWN for unobserved mechanisms; never auto-accept generated program outputs as ground truth |

## WC-F06 — No proactive falsification; reactive refinement samples one wrong example and can accept narrow patches

| Field | Record |
|---|---|
| **ID** | WC-F06 |
| **Environment** | Source audit + Test D deterministic partial-model probes (`experiments/test_d_falsification.py`) |
| **Reproduction** | `python experiments/test_d_falsification.py`; inspect `agent.py:136-193`, `refine_transit.py:12-122`, `synthesizer.py:241-325` |
| **Expected** | After a model fits observed data, actively search for boundary/reordered/invalid/rare-state counterexamples and correct underlying mechanism with regression checks |
| **Actual** | No test-generation function exists; refinement triggers only when a new observed experience mismatches; `RefineTransitAction.main_call` samples exactly **one random wrong experience** (`wrong_key_indexes size=1`) + up to 3 correct examples. Deterministic narrow-patch experiment: patch special-casing stored `write(f0,1)` case is **accepted** by `TransitEvaluator` (success_ratio 1.0 on 6 stored experiences) while still failing held-out read-only write variants (8/9 vs full 9/9; wrong accepted 1). Our proactive BFS extension detected 15/18 cases (median 96 steps) vs reactive random 15/18 (median 19) within 400-step budget (extension not optimized; SWE reactive missed 3/3 while proactive caught 3/3) |
| **First divergence** | First held-out boundary/rare combination not in stored experience (e.g., FS write(f0,2) or write(f1,1) after chmod_ro) |
| **Generated program** | Narrow patch code in `experiments/test_d_falsification.py`; `traces/counterexamples/falsification_rows.json` |
| **Counterexample** | Patch passes stored set, fails unseen read-only write |
| **Source functions** | `agent.py:164-193`, `evaluator.py:68-180`, `synthesizer.py:247-271`, `refine_transit.py` |
| **Root cause** | Confirmed: reactive CEGIS without active falsification/held-out regression; one-example sampling; evaluator checks only stored experiences |
| **Severity** | High |
| **Downstream** | Models appear consistent on training data but fail boundaries/rare states; repeated contradictions needed; regression risk |
| **Minimal correction** | Deterministic proactive counterexample generator (boundaries, repeated/reordered/invalid actions, rare states, delayed/side effects, changed dependencies), counterexample minimization, independent held-out regression suite, reject/rollback on regression; refine with multiple representative counterexamples |

## WC-F07 — Optimistic model editing and reward-chasing exploration can invent favorable facts; no separation from verified knowledge

| Field | Record |
|---|---|
| **ID** | WC-F07 |
| **Environment** | Source audit + Test B deterministic MCTS + Test J RL corpus |
| **Reproduction** | `python experiments/test_b_efficiency.py`; `python experiments/test_j_rl.py`; inspect `planner/mcts.py:BM25RewardFunc`, `refine_to_plan.py`, `synthesizer.py:327-348` |
| **Expected** | Optimism selects informative experiments and hypotheses are quarantined from verified facts/RL data |
| **Actual** | BM25 fake reward is keyword overlap (`fake_reward += idf*count*...` divided by mission length) added to true model reward; MCTS explores high predicted reward (mean max reward 20.28 vs random 4.33) with fewer unique state-actions (55.1 vs 76.8); `refine_to_plan` asks LLM to rewrite transit/reward so a failed plan succeeds without new environment evidence; unvalidated optimistic reward/done model produced 921/1,800 false completions and 429/1,800 reward hacks (Test J), contamination detection 0% |
| **First divergence** | Planning failure → model edit; or planner chooses high-reward path over distinguishing test |
| **Generated program** | Optimistic stand-in code in `experiments/test_j_rl.py`; generated LLM code traces in `traces/programs/` |
| **Counterexample** | False completion corpus rows in `traces/rl_corpus_samples.json` |
| **Source functions** | `planner/mcts.py:122-169`, `refine_to_plan.py:12-128`, `agent.py:94-134` |
| **Root cause** | Confirmed design: optimism is an unverified model edit + keyword heuristic, no separation/validation |
| **Severity** | Critical for planning trust and RL |
| **Downstream** | False goal completion, reward hacking, contaminated experience, wrong policy |
| **Minimal correction** | Replace keyword fake reward with information-gain/active distinguishing objectives; treat optimistic edits as unverified hypotheses in a separate branch; require independent counterexample validation before merging into model/RL data; reject reward hypotheses that cannot be verified against environment observations |

## WC-F08 — Transfer validation absent; silent negative transfer; generic probes false-accept changed mechanisms

| Field | Record |
|---|---|
| **ID** | WC-F08 |
| **Environment** | Test G 36 deterministic transfer pairs + local LLM warm-start subset |
| **Reproduction** | `python experiments/test_g_transfer.py`; results `results/test_g_transfer.json` |
| **Expected** | Recognize when prior code/encoding no longer applies and validate before trusting transferred rules |
| **Actual** | Upstream transfers transit code unchanged across environments/missions and only guesses new reward from nearest mission text (`guess_reward.py`); no diff/schema/action-semantics check. Deterministic pairs: action_rename/polarity zero-shot accuracy 0% with 100% wrong accepted; parameter/capacity/domain shifts 8.2–13.7% wrong accepted; dependency rewire 99.7% (masked). 10-probe validation extension false-accept 83.3% threshold / 66.7% capacity / 100% dependency because probes set all deps and miss boundaries |
| **First divergence** | First target action/state affected by changed semantics; accepted silently |
| **Generated program** | `traces/counterexamples/transfer_mismatches.json`; LLM warm-start `traces/programs/llm_transfer/` |
| **Counterexample** | FS/action-renamed source code produces unchanged state for `toggle_x` while truth toggles `a` |
| **Source functions** | `agent.py:215-225,290-324`, `guess_reward.py`, `refine_to_plan.py` |
| **Root cause** | Confirmed: transfer is template editing/copying without validation |
| **Severity** | High |
| **Downstream** | Negative transfer, stale plans, wrong actions in changed environments |
| **Additional evidence** | Local-LLM warm-start on action-rename target raised `AssertionError: len(crt_experiences) == 0` at `synthesizer.py:250` with 0 LLM calls (no target experience matched source code) — refinement cannot start from a wholly invalid prior; parameter-threshold warm-start used 6,244 tokens vs 3,621 scratch (1.72×) with same 100% held-out accuracy |
| **Minimal correction** | Explicit capability/schema/action contracts; diff models; target-specific distinguishing probes (boundary/dependency-specific) before accepting; fail-closed reject on mismatch; encoded calibration evidence in provenance/version fingerprint |

## WC-F09 — Hidden drift detection gated by buffer threshold; unexercised changes invisible; correction depends on LLM

| Field | Record |
|---|---|
| **ID** | WC-F09 |
| **Environment** | Test H: 6 hidden mechanisms × (6 targeted + 6 avoiding cases); 20-case actuator polarity |
| **Reproduction** | `python experiments/test_h_drift.py`; results `results/test_h_drift.json` |
| **Expected** | Detect invalidated rules before acting with stale model; recover cheaply |
| **Actual** | Targeted exercised mechanisms detected 36/36 after first mismatch; avoiding policies 0/36; 20-case polarity detected 20/20 with buffer≥10 latency 1, but with buffer=3 effective detection delayed to step 20 with 19 wrong predictions before detection due `len(buffer)<minimum and cur_step<20` gating (`agent.py:181-184`); native correction requires LLM refine (no deterministic recovery); our re-probe extension needed 3 probes for 100% post-correction accuracy |
| **First divergence** | For avoiding policy, never; for buffer<10, mismatch occurs at step 1 but `evaluate_and_update` is skipped until cur_step≥20 |
| **Generated program** | `traces/counterexamples/drift_cases.json` |
| **Counterexample** | Polarity flip cmd1: model predicts active=1; truth active=0 after flip |
| **Source functions** | `agent.py:136-193`, `agent.py:181-184`, `model.py` (Phase-15 SafeDecisions reference), `refine_transit.py` |
| **Root cause** | Confirmed: detection semantics require observed contradiction and buffer threshold; no background/active probe; correction LLM-only |
| **Severity** | High |
| **Downstream** | Stale decisions/executions before detection, especially early episodes or unexercised controls |
| **Minimal correction** | Remove/adjust buffer gating for discrepancy checks; maintain fingerprint of calibration evidence; run targeted re-probes when drift suspected; deterministic recalibration path with versioned evidence |

## WC-F10 — Eval/cache/revision implementation defects and inefficiencies

| Field | Record |
|---|---|
| **ID** | WC-F10 |
| **Environment** | Source audit; native run cache evidence |
| **Reproduction** | Inspect files/lines below; native second run `minigrid_default_plan_obj` (0 LLM calls due cache) |
| **Expected** | Correct request accounting/evaluation semantics and safe cache behavior |
| **Actual** | (a) `refine_transit.py:47-51` and `refine_reward.py:60-63` call LLM twice per refinement (first untracked); (b) `guess_reward.py:23-32` token-truncation loop never updates sample text; (c) `synthesizer.py:709` resets `start_time` each loop so `budget` is per-step not total; (d) `mcts.py` `agent.py:111` planning budget multiplied by 3; (e) upstream LLM SQLite cache helped second native run return cached responses with 0 new calls, masking provider/model changes; (f) `evaluator` full-history replay O(|buffer|) each step; (g) `WorldModel._extract_api` brittle difflib assertion; (h) `ActionSpace.sample` missing `random` import; (i) experience buffer key includes exact tuples so duplicates collapsed; synthesis cache never loaded (`loaded_cache_flag=False`) |
| **First divergence** | First refinement/cache hit/step-budget overflow |
| **Generated program** | `traces/native_repro/minigrid_default_plan_obj` output (cached model/template) |
| **Counterexample** | Native run 2 calls=0; smoke refinement guard logs show extra call |
| **Source functions** | lines listed above; `llm_utils.py:67-102` cache |
| **Root cause** | Confirmed code defects/inefficiencies |
| **Severity** | Medium (cost/correctness/reproducibility) |
| **Downstream** | Doubled API cost, wrong budget guarantees, stale model reuse, performance degradation on long buffers |
| **Minimal correction** | Fix duplicate calls, truncation bug, total-budget timer; key cache by provider/model/version/prompt hash and invalidate on model/provider change; bounded/compressed experience replay; deterministic ordering; remove brittle string asserts |

## WC-F11 — Born from lack of deterministic verification: no translation path to SafeDecisions Graph IR

| Field | Record |
|---|---|
| **ID** | WC-F11 |
| **Environment** | Generated LLM program AST audit + SafeDecisions Graph IR inspection |
| **Reproduction** | `python experiments/test_i_efficiency.py`; results `results/test_i_efficiency.json` |
| **Expected** | Generated models can be lowered into typed Graph IR for deterministic verification/execution |
| **Actual** | No Python importer exists upstream; generated programs use arbitrary Python (string action parsing, dynamic dict keys, helper functions, loops, verbose dict literals). Heuristic direct-subset audit: see translation section in Test I report; most generated programs not directly translatable; Python is Turing-complete |
| **First divergence** | Parsing/lowering stage for any program using action string parsing/dynamic keys |
| **Generated program** | `traces/programs/**` |
| **Counterexample** | Program AST feature counts in `results/test_i_efficiency.json` |
| **Source functions** | WorldCoder has no Graph IR; SafeDecisions Graph IR spec (`reports/GRAPH_IR_SPECIFICATION.md`) |
| **Root cause** | Representation mismatch: free Python world model vs finite typed rule IR |
| **Severity** | Medium (for adopting both) |
| **Downstream** | Cannot directly combine WorldCoder generated models with SafeDecisions deterministic execution |
| **Minimal correction** | Restrict generated programs to a typed DSL/lowerable subset (state variable assignments/expressions, entity-indexed variables, action pre/effects) or use it only as an LLM proposal followed by deterministic formalization; validate equivalence via differential testing |
