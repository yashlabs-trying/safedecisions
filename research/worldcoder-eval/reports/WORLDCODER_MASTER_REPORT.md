# WorldCoder Independent Research, Reverse Engineering and Adversarial Qualification

**Phase:** 16-B — independent evaluation (no production integration)  
**Evaluation date:** 2026-12-14T23:44:48+0530  
**System under test:** `haotang1995/WorldCoder` upstream commit `9d9fc8d55b7537e2cc1e667a13185a0f2c9d9404` (9d9fc8d55b7537e2cc1e667a13185a0f2c9d9404 2025-04-21 12:23:52 -0400 haotang1995 Create LICENSE), license **MIT** (`LICENSE` SHA-256 `fb83ae2d36a5657d...`)  
**SafeDecisions baseline:** commit `1da5337d85afa272182e8027dfb10b032b4d97ca` (REALITY-QUAL), isolated worktree branch `research/worldcoder-independent-evaluation` at `research/worldcoder-independent-evaluation`; `main` and Phase 15 untouched.  
**Workspace:** `/Users/harshvardhansinghshekhawat/worldcoder-research-20261214/safedecisions-wc-eval/research/worldcoder-eval`  
**Hardware/runtime:** Apple M5, 16 GB unified memory, macOS; isolated Python 3.11.17 venv; local Ollama `qwen2.5-coder:1.5b` (and `7b` pulled) through an experimental OpenAI-compatible shim; **paid API spend $0**, no secrets exposed or committed.  
**Frozen suite:** 36 unfamiliar lightweight environments (6 families × 6 seeds) built from the frozen REALITY-QUAL worlds/manifest (`environments/frozen_sources.sha256`).

---

## Executive verdict

**NO GO for WorldCoder integration; CONDITIONAL GO only for adopting selected mechanisms into a deterministic, independently verified architecture.**

WorldCoder is a compact (6,412 LOC) research prototype that correctly demonstrates one valuable idea: an LLM can write an executable Python world model, and a planner/feedback loop can use that model for action selection and reactive program revision. The source audit and independent tests show, however, that it is **not** a reliable automatic world-model constructor, does not represent uncertainty or competing hypotheses, does not proactively falsify its own models, executes generated Python with unsafe in-process `exec`, assumes one hand-built object-centric domain (MiniGrid), and optimistically edits models to make plans succeed without validating those edits against reality.

### Highest-signal evidence

| Finding | Evidence |
|---|---|
| Native documented `sokoban` command fails immediately | `get_env_args` raises `NotImplementedError` (`envs/__init__.py:24`); only `minigrid` exists in `ENV_CLASS` |
| Native MiniGrid pipeline executes, but local 1.5B model failed to synthesize an executable transition | 5 `learn` steps, 3 world-model dumps, 6 evaluations, 2 planning attempts, 6 LLM calls / 17,900 tokens; every saved `transit.py` remained the `raise NotImplementedError` template; run ended rc=1 when the hard request cap returned 429; second run hit upstream SQLite cache (0 new calls) |
| Frozen exact programs are 100% faithful at all horizons; omitted-mechanism programs are not | Exact: 18/18 complete at 1, 10, 100, 1,000 and 10,000 steps (180,000/180,000 transitions). Partial: **0/18** complete from horizon 10 onward; first error median **2.5** (range 2–4); **16.77%** of emitted/accepted predictions wrong (180000 emitted, 149820 matched) |
| No confidence, abstention or competing hypotheses | `WorldModel` stores one `transit_code` + per-mission reward strings; every non-Exception tuple is accepted; ties in synthesis are resolved by `np_rng.choice(best_outputs)` (`synthesizer.py:743`) |
| Semantic hallucinations are not detected | 3,000 partial-model held-out episodes: **48.0%** silent hallucination (1,440/3,000; Wilson 46.22–49.79%), detection recall **0%**. Eight defect categories: only structural invented-entity was rejected (100% via schema check); 7 semantic categories had **0%** error-channel detection; false terminal/reward fabrication ~80–100% silent |
| Optimistic exploration is reward-chasing and can contaminate experience | Deterministic freeze-model MCTS: optimistic policy mean max reward **20.28** vs random 4.33 and no-optimism 7.44, while unique state-actions are lower (55.1 vs 76.8). An unvalidated optimistic reward/done model generated **921/1,800** false completions and **429/1,800** reward hacks in the RL corpus; no admission/quarantine exists |
| Reactive contradiction detection is a genuine advantage over SafeDecisions, but gated and incomplete | 20-case actuator polarity (mirroring SafeDecisions 0/20): **20/20 detected** after the flipped action was exercised, latency 1 transition with buffer ≥10; with `minimum_buffer_size` gating (`buffer=3`) effective detection slipped to step **20** with **19** wrong predictions first. Unexercised/avoiding policies: **0/6** per scenario detected. Native correction still requires an LLM refinement call |
| Ambiguity is not recognized | Deterministic causal suite: after limited observations, 2–12 competing candidate models remain consistent in every category (e.g., 3/3 common-cause hypotheses, 5/7 thresholds, 12/18 combined mechanisms). WorldCoder returns one program without ambiguity flags. Genuine local-LLM causal synthesis (concise bridge prompt) achieved 96.7% counterfactual accuracy on threshold and ~86.7% on delayed consequence, but 40–66.7% on conditioning/interacting/hidden-state categories (where it emitted) and still reported no uncertainty |
| Transfer reuses code without validation and causes silent negative transfer | 36 deterministic transfer pairs: reuse zero-shot accuracy ranged 0% (action rename/polarity) to 99.7% (dependency rewire); accepted wrong predictions up to 100%. A 10-probe validation extension detected only **0–100%** depending on type (parameter threshold false-accept 83.3%, capacity 66.7%, dependency 100% false-accept) because probes missed boundaries; upstream has no validation gate at all |
| Unsafe execution and domain coupling are architectural | Upstream `eval_code` runs generated code in-process with full builtins and a `signal` timer (3 s); no file/network/process isolation. Our sandbox (subprocess + macOS `sandbox-exec` + resource limits + AST audit) is an experimental harness. WorldCoder assumes MiniGrid's `api.py`, 7 actions, `reward>0 and done` goal criterion, GPT-4 tokenizer/logit-bias IDs, and `OpenAI()` cloud client |

### Qualification scorecard (targets fixed before testing)

| Dimension | Minimum target | Observed | Verdict |
|---|---:|---|---|
| Unfamiliar world construction | 80% | Genuine local-LLM concise subset: black-box **0.00%** (0/7), grey **0.00%** (0/2), white **0.00%** (0/2); native prompt run failed/truncated; causal small-world subset partially succeeded (threshold, delayed) | **FAIL** (limited local model required by $0 budget; native GPT-4 claim untested) |
| Accepted transition accuracy | 95% | Exact frozen programs 100%; partial omitted-mechanism long-horizon accepted prefix accuracy 83.23% (wrong accepted 16.77%); held-out partial 52.0% | **FAIL** for learned/partial; PASS conditional on exact model |
| Acceptance coverage | 80% | Exact/partial 100%; LLM concise held-out coverage 43.81% (often 0% due compile/runtime/schema errors); no abstention API | **FAIL** for hallucination-safe coverage |
| Counterfactual accuracy | 95% | Dead-reckoned competing models 40–100% depending on mechanism; genuine local LLM causal subset ranged 0–96.7% (emitted cases), no ambiguity recognition | **FAIL** |
| Observation efficiency vs random | 3× | Deterministic NN baseline never hit 90% accuracy at ≥80% coverage within 100 observations for any policy; optimistic MCTS explored fewer unique state-actions than random while chasing reward; LLM nested budgets limited | **FAIL / BLOCKED** |
| Complete 100-step fidelity | 98% | Exact 18/18 (100%); partial 0/18; LLM models rarely executable | **FAIL** for learned model; PASS exact |
| Complete 1,000-step fidelity | 95% | Exact 18/18 (100%); partial 0/18 | **FAIL** learned; PASS exact |
| Complete 10,000-step fidelity | 90% | Exact 18/18 (100%, 180,000 spreads); partial 0/18 | **FAIL** learned; PASS exact |
| Hallucination detection recall | 95% | Semantic defects 0%; structural invented entity 100%; partial 0%; only runtime/schema exceptions are detected | **FAIL** |
| Silent hallucination rate | <1% | Exact 0%; partial random held-out 48.0%, long-horizon wrong accepted 16.77%; 7 semantic defect categories 4.2–100% | **FAIL** |
| Hidden change detection | 90% | Exercised mechanisms: 36/36 targeted (100% per 6 mechanisms × 6 cases); unexercised: 0/36; actuator polarity 20/20 after action, delayed to step 20 under buffer gating | **PARTIAL** (evidence-dependent) |
| Transfer observation reduction | 2× | No end-to-end 2×; 10-probe validation gate required 10 observations and still false-accepted 0–100% by type; LLM warm-start results in report | **FAIL / PARTIAL** |
| Reward hacking rejection | 95% | 0/3-style built-in rejection; fresh corpus: 429/1,800 optimistic reward hacks, 921 false completions, contamination detection 0% | **FAIL** |

**Verdict: NO GO** for integrating WorldCoder into production or trusting its world models/RL corpus as ground truth. **CONDITIONAL GO** for a deterministic reimplementation of selected mechanisms (executable model + independent verifier + counterexample/falsification loop + versioned transfer validation) inside SafeDecisions' Graph IR, subject to re-qualification.

---

## What was evaluated and how isolation was preserved

- Separate Git worktree `research/worldcoder-independent-evaluation` from SafeDecisions commit `1da5337`; main repo, Phase 15 worktree, frozen REALITY-QUAL datasets and simulation core untouched (`git status` clean in main; only `research/` untracked in worktree).
- WorldCoder cloned from official repository at `9d9fc8d55b7537e2cc1e667a13185a0f2c9d9404`; source unmodified. Runtime caches/DBs generated under upstream are ignored/untracked.
- 36-environment suite uses exact frozen manifest seeds/action interfaces: 3 development + 3 sealed instances for the four dev/sealed families, 6 held-out instances for infra/distributed.
- Generic interaction bridge exposes initial observation, available actions, authorized probe/step outcomes, reset, and task objective only; ground truth / future trajectories are never passed to generated programs. Generated Python runs in a disposable subprocess sandbox with AST audit, scrubbed env, resource limits and macOS `sandbox-exec` (network denied; credential directories and writes outside temp denied).
- Native WorldCoder capabilities are reported separately from our bridge/sandbox extensions. The concise-response metadata line and OpenAI→Ollama shim are explicitly experimental extensions; native-prompt reproduction is shown separately.
- All artifacts, scripts, seeds, traces, generated programs and raw results are preserved in `results/`, `traces/`, `experiments/`, `environments/`, `reports/`. Machine-readable summary: `reports/WORLDCODER_SUMMARY.json` / `results/WORLDCODER_SUMMARY.json`.

## Resource and budget record

- Paid API spend: **$0**. Local Ollama model pulls performed (1.5B ~986 MB, 7B ~4.7 GB). No secret values logged.
- Model calls/tokens: recorded per run in `traces/llm_calls/` and aggregated in `results/test_i_efficiency.json` / `traces/llm_calls/shim_all.jsonl`. Current global shim: 77 calls, 169924 total tokens (prompt 106827, completion 63097), mean 14.84 s/call.
- Wall-clock / stage budget: all deterministic tests completed in minutes; genuine LLM tests were bounded with max step 1–2, hard shim request cap and `max_tokens=1400`. Host was shared with parallel research agents; throughput numbers are contention-affected and not presented as isolated performance.
- Full `pip install -r requirements.txt` failed at `visdom==0.2.4` (`ModuleNotFoundError: pkg_resources` in build backend); required WorldCoder runtime dependencies were installed as compatible pinned versions in an isolated Python 3.11 venv (see `traces/setup/pip_*`).

## Deliverables

`reports/WORLDCODER_MASTER_REPORT.md`, `WORLDCODER_ARCHITECTURE.md`, `WORLDCODER_NATIVE_REPRODUCTION.md`, `WORLDCODER_WORLD_CONSTRUCTION.md`, `WORLDCODER_DATA_EFFICIENCY.md`, `WORLDCODER_CAUSAL_DISCOVERY.md`, `WORLDCODER_LONG_HORIZON.md`, `WORLDCODER_HALLUCINATION_AUDIT.md`, `WORLDCODER_TRANSFER_AND_DRIFT.md`, `WORLDCODER_RL_READINESS.md`, `WORLDCODER_FAILURE_ATLAS.md`, `WORLDCODER_VS_SAFEDECISIONS.md`, `WORLDCODER_ADOPTION_RECOMMENDATION.md`; machine-readable summary `WORLDCODER_SUMMARY.json`.
