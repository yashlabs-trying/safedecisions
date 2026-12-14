# SCHEMA Architecture Audit

**Upstream:** `https://github.com/guanning03/Schema`  
**Commit:** `7378c651dde2279d41b6e5db1cba684fbcff1757` (2026-10-06T16:45:36-04:00, branch `main`)  
**License:** MIT (sha256 `d28975f7…` of `LICENSE`); `digbench/basic_harness/LICENSE` is separately MIT. No weights are vendored.  
**Paper:** arXiv:2609.39140; project: schema-harness.github.io (both reachable; code examined in preference to paper claims).  
**Inspected on:** Apple M5, 16 GB, macOS 26.6.2, Python 3.12.15 venv, Rust-free Python stack.  
**Boundary:** This audit is of native upstream Schema under `research/schema-eval/upstream/`. The independent bridge under `research/schema-eval/harness/` is **not** upstream Schema and is reported separately.

---

## 1. What Schema actually is

Schema is a **model-agnostic agent harness around an external coding CLI** (Claude Code or Codex CLI) specialized to ARC-AGI-3-style grid games (with separate harnesses for DiG-bench and MazeBench). The loop is:

```
environment observation (grid + legal actions)
        │
        ▼
WorldModelAgent._deliberate ──► external coding CLI turn (system prompt + tools)
        │                             ├─ read/write/edit world_model.py
        │                             ├─ backtest (replay history through code)
        │                             ├─ run_bfs (plan inside code)
        │                             ├─ model_predict / read_history / inspect_grid
        │                             └─ commit_actions(plan)
        ▼
_execute(plan): env.step one by one; _model_step_ok checks prediction after each step
        │ mismatch
        ├─ emit ModelMispredicted; drop rest of plan; next turn sees NOTE + history
        └─ loop until win / action budget / circuit breaker
```

There is **no neural network inside Schema**; intelligence comes from the coding CLI. The harness contributes persistent executable artifacts, tools, replay, planning, and verification.

### Core source map

| Function / component | File:lines | Role |
|---|---|---|
| CLI entry | `arc-agi-3/agent/world_model/solve.py:71` | chooses game/provider/model, creates workdir/events, starts agent |
| Environment wrapper | `arc-agi-3/env/arc_env.py:11` | offline ARC `Arcade` wrapper around bundled assets |
| Main loop | `arc-agi-3/agent/world_model/agent.py:130` | observe → deliberate → execute → snapshot |
| Turn prompt / tool dispatch | `agent.py:416` (`_deliberate`) and `tools.py:573` (`dispatch`) | builds observation + notes + history context, runs tools |
| Commit parsing | `agent.py:523` (`_parse_commit`) | parses action plan; action 6 requires x,y in 0..63 |
| Step verification | `agent.py:375` (`_model_step_ok`), `agent.py:175` (`_execute`) | compares predicted vs actual grid/flags **after** each action; drops remaining plan on mismatch |
| Generated model API | `world.py:66` (`CodeWorldModel`) | `step(grid, action)` or `predict(state, grid, action)` + optional `init_state`, goal/heuristic predicates |
| Restricted code load | `world.py:17–43` (`_SAFE_BUILTINS`, `_safe_import`, `_exec_code`) | removes open/eval/exec, whitelists six imports; exhaustive sandbox escape still possible (see audit) |
| History replay / backtest | `world.py:483–568` (`_score_step`, `backtest_rollout`) | replays only recorded history; checks grids on non-terminal steps and flags on every step |
| Planning | `world.py:230–451` (`_search`, `bfs`) | BFS/A* over generated model; prunes `info["dead"]`; bounded nodes/time/depth |
| Tool implementations | `tools.py:152–561` (specs), `601–1702` (`ToolBox`) | backtest, history, file I/O, shell/python, model predict, BFS |
| Prompt | `tools.py:152–183` (`SYSTEM_PROMPT`) | "hypothesize, certify, plan, act with verification"; explicitly says backtested model is only checked on seen transitions |
| Codex driver | `codex_cli_driver.py:205–748` | spawns Codex CLI, local HTTP MCP server, thread resume, isolated `codex_home`, copies auth |
| Claude driver | `claude_driver.py:321–781` | same protocol via Claude Code stream-json; account pool/usage probing |
| Events / artifacts | `events.py`, `run_records.py`, `agent.py:273–336, 590–768` | `events.jsonl`, `notes.md`, `world_model.py`, snapshots, git commits/tags, session copies |
| Driver budgets | `budgets.py` | BFS 600 s, tool cap 660 s, step check 60 s (Claude/Codex turn idle timeout separately) |
| Timesteps / animation | `timestep.py` | records post-action frames, intermediates, flags; delta encoding for events |
| Sandboxed executor | `arc-agi-3/sandbox/*` | optional container jail for Claude (`--jail`), not used by default and not supported for Codex (`solve.py` errors if `--jail` + codex) |

The same architecture is duplicated in `digbench/schema/` and `mazebench/` with benchmark-specific env/tool files.

---

## 2. Reverse-engineering the 15 operations

| # | Operation | Actual implementation | Determinism / dependency |
|---|---|---|---|
| 1 | Initial environment discovery | `ArcEnv` creates a local ARC game and returns the initial grid/state. No general filesystem/DB/process discovery exists. | Deterministic env; environment type is supplied by benchmark harness. |
| 2 | Observation representation | `TimeStep`/`FrameData`: 2-D integer grid (up to 64×64), state enum, levels, legal action IDs; optional intermediate animation ticks. Prompt renders grid as hex with coordinates. | Deterministic encoding. |
| 3 | Action-space discovery | `_legal` reads `frame.available_actions`; for ARC actions are predefined IDs 1–7 with action 6 click(x,y). Prompt hard-codes RESET=0, click=6, "other actions must be discovered". | Action space is **predefined/received**, not discovered from arbitrary interfaces. |
| 4 | Hypothesis generation | Entirely the coding CLI model; no built-in hypothesis engine, no ensemble, no information-gain scorer. | LLM reasoning; tool outputs condition next turn. |
| 5 | World-model program synthesis | LLM writes `world_model.py` via `write_file`/`edit_file`; `_install_model` compiles/loads it into `CodeWorldModel`. | LLM; deterministic loader. |
| 6 | State representation | Model may be stateless `step(grid, action)` or stateful `predict(state, grid, action)->(grid,info,next_state)` with optional `init_state(entry_grid)`; state is whatever Python object the model chooses, reconstructed by `rollout_state` over history. | LLM chooses representation; harness supports arbitrary hidden state. |
| 7 | Transition generation | Generated Python code; allowed imports numpy/math/collections/itertools/functools/heapq. `predict`/`step` returns grid/list + optional flags. | LLM-authored code; deterministic execution per call. |
| 8 | Interaction history management | `WorldModelAgent.timeline: list[TimeStep]`; events appended to `events.jsonl`; snapshots in workdir git; `read_history` filters and summarizes. | Deterministic. |
| 9 | Backtesting | `backtest_rollout` replays **all recorded history** through current/candidate model; `tool_backtest` reports correct/total, mismatches, predicted/actual grids, `win_condition` coherence, heuristic validity, predict speed. | Deterministic; tests only recorded transitions. |
| 10 | Counterexample generation | No proactive generator. Counterexamples arise from (a) actual action mismatch during `_execute`/`_model_step_ok`; (b) `backtest` mismatches the LLM chooses to inspect. | Passive/reactive; LLM decides whether to probe. |
| 11 | World-model correction | LLM edits/replaces `world_model.py`; if compile/load fails previous model remains active (`_install_model`). No persisted revision DAG beyond workdir git commits and snapshots. | LLM; deterministic versioning of file only. |
| 12 | Planning | `run_bfs` calls `bfs`/`_search` inside model; start state reconstructed by `rollout_state`; finds win/level_up/is_goal; A* if `bfs_heuristic`; prunes dead; bounded by nodes/depth/time. | Deterministic given model; not optimal if heuristic greedy fallback. |
| 13 | Execution verification | `_execute` checks legal action, then executes one action, compares predicted grid/flags to actual via `_model_step_ok`; on mismatch emits `ModelMispredicted`, sets `last_surprise`, and drops remaining plan. | Deterministic checker; verification occurs **after** physical action. |
| 14 | Memory persistence | `world_model.py`, `notes.md` (capped at 4,000 chars in prompt), `events.jsonl`, `.git` commits/tags, `snapshots/cleared_level_N.py`, sessions; `--resume` replays timeline into fresh env. | Deterministic artifacts; no cross-environment store. |
| 15 | Failure recovery | Next turn sees mismatch note; may run backtest, rewrite model, replan. `_SESSION_RESET_AT=3`, `_NO_COMMIT_LIMIT=10`, zero-output backoff, driver retries, compile failure keeps old model. | LLM-driven; no rollback of physical actions. |

### Answers to the architecture questions

- **Deterministic parts:** environment step, model loading/execution (given code), backtest replay, BFS/A* search, event log, git snapshots, step mismatch check, action legality parsing. **LLM-dependent:** hypothesis generation, code authoring/repair, probe selection, goal/intention interpretation, deciding which backtest mismatches matter. There is no learned model and no deterministic mechanism discovery outside the LLM.
- **Manually supplied semantics:** benchmark is hard-coded to grid + predefined action IDs; grid rendering, action 6 click, no-op defaults, info flags, goal predicates, and the entire tool vocabulary are human-designed. For ARC, the game itself is manually supplied by ARC assets; for DiG/Maze the adapters are benchmark-specific.
- **Does it discover the state representation?** Not automatically. The model *may* invent a hidden state in Python (`predict(state, ...)`), but the harness does not infer a state schema, validate its sufficiency, or represent uncertainty. Hidden state is possible; no state abstraction discovery component exists.
- **Does it discover actions or receive predefined action space?** Receives legal action IDs from the environment. It must discover *effects*, not action existence.
- **Can it represent hidden state?** Yes, if the LLM chooses a stateful `predict`/`init_state`; `rollout_state` reconstructs it. This is a genuine useful mechanism. Our bridge solved 4/7 at 32 actions; hidden state cases (state machine/delayed resource) remained hard at low budgets.
- **Multiple competing hypotheses?** No. There is one installed `world_model.py`; candidate files can be backtested by path, but no belief distribution, parallel hypotheses, or hypothesis portfolio.
- **Explicit model completeness reasoning?** No explicit uncertainty/completeness field. Prompt warns backtested programs are only checked on seen history; model may overwrite; no UNKNOWN/confidence. `notes.md` is free text.
- **Proactive counterexample search?** Not by harness. `backtest` is proactive only over recorded history; LLM may choose exploratory actions, but no deterministic experiment planner/information-gain objective.
- **Does successful backtest establish anything beyond consistency?** **No.** It establishes fit to recorded history only. In our bridge, budget-5 models passed 5/5 backtest but held-out 100-step accuracy was 0.00–0.06; sealed `software_systems-3` passed 32/32 backtest then scored 0.0 on held-out random actions (first error at step 1). Native ARC backtests reached 15/16 (ls20 final recorded), 25/25 (vc33), 32/32 (sc25) but do not establish unseen-action correctness.
- **Can it generalize without further model calls?** Only if the synthesized Python program correctly captures the mechanism; freezing a model executes it without LLM calls (good). Our bridge shows 4/7 extended models generalized to 10,000 held-out steps; 2/36 low-budget models did. When it fails, it does not correct without another model call.
- **Cross-environment transfer?** Native upstream has none: each run is a fresh workdir/code world; no rule store, applicability conditions, evidence, or invalidation. Session/notes are per-workdir. Our bridge transfer is an experimental extension (see `SCHEMA_TRANSFER_AND_DRIFT.md`).

---

## 3. Native strengths and real mechanisms

1. **Persistent executable model synthesis:** generated `world_model.py` is real code, not text; it is loaded and executed by the harness. In our three native runs, final models were 26, 55 and 59 lines; all cleared 1–2 levels.
2. **History replay/backtest:** a genuine consistency checker with viz of mismatches and win-condition coherence.
3. **Bounded planning inside generated model:** BFS/A* with dead-state pruning and deterministic budget; `BFS_SEARCH_S=600`, node/depth limits. This separates cheap lookahead from real actions.
4. **Step-by-step execution verification:** every committed action is checked against the model's prediction; on mismatch, remaining actions are dropped and the model receives a note. This is the most valuable behavioral mechanism for counterexample-driven correction.
5. **Stateful model contract:** `predict(s,g,a)` allows hidden state and entry-grid initialization; the harness reconstructs state during replay.
6. **Artifact provenance:** per-turn git commits, tags at level completion, snapshots, events.jsonl, notes.md, session capture; `--resume` replays history into a fresh env and reports divergence.
7. **Model-agnostic driver design:** Claude Code and Codex CLI both supported with MCP tools; Codex driver includes local HTTP MCP server, isolated config, thread resume, and usage/event logging.

---

## 4. Hard-coded assumptions and weaknesses

- **Benchmark/domain specificity:** `WorldModelAgent` assumes 2-D grid observations, action IDs 1–7, action 6 clicks, `FrameData`, levels/win semantics, and an ARC-like environment. It cannot ingest arbitrary filesystem/DB/queue observations without a new bridge; DiG and Maze have separate copies. Native Schema is not a general software-environment constructor.
- **LLM is the entire inductive engine:** no deterministic rule learner, no symbolic regression, no causal identification, no active-learning acquisition function. Failures are primarily model/synthesis limitations, not executor bugs.
- **Single hypothesis / no uncertainty:** no calibrated confidence, no UNKNOWN state, no competing mechanisms; a wrong model can be "certified" on history and then confidently plan from it.
- **Backtest circularity:** backtest uses the same generated code and recorded history; it can prove self-consistency and catch regressions, not truth. It is an excellent regression test, not a verification of generalization.
- **Context growth:** Codex driver resumes a single thread with no compaction; native `sc25` grew from 22,392 to 1,802,566 input tokens per turn (17.7M cumulative input for 23 turns; 399 s). Per-turn token cost scales roughly linearly/quadratically with session length; long runs become expensive and may hit context limits. Claude Code may auto-compact; Codex path did not in our run.
- **No cross-environment transfer:** every `WorldModelAgent` starts fresh; notes and code are not reused across runs, and no applicability/invalidation metadata exists.
- **No general reset/rollback semantics:** model state is reset per level/entry grid; physical env actions are irreversible from the harness; only arena-level RESET action is available.
- **LLM loading single model:** `_install_model` keeps prior model if new one fails compile; no side-by-side evaluation of candidate programs except `backtest path`.
- **Prompt-injected environment content:** `notes.md` is shown to the model; environment text (if any) could influence it. For native ARC grids are numeric; our bridge's raw numeric observations avoid text injection. `run_shell` can read arbitrary files such as copied auth (below).
- **Resource limits:** `WorldModelAgent` `--steps` bounds actions, but the LLM can use up to `_TOOL_BUDGET=100` tool calls per turn and no cost/token budget is enforced inside Schema; Codex CLI account limits are handled reactively (`limit` cooldowns), not budgeted prospectively. `--max-hours` is not a solver flag; wall time depends on external timeout/Slurm wrapper.
- **Portability:** ARC `ArcEnv` and requirements installed cleanly on macOS arm64 Python 3.12; however `--jail` requires podman/docker/enroot and is Claude-only; Maze requires Linux + `bwrap` + external engine; DiG requires external token. The full benchmark suite is not self-contained on macOS.

---

## 5. Security audit (disposable synthetic tests)

Test evidence: `research/schema-eval/results/mechanism_audit.json`; source lines above. Tests were run with disposable temp files and no real credentials.

| Finding | Severity | Evidence |
|---|---:|---|
| **Generated world-model sandbox escape** | Critical | `CodeWorldModel` uses restricted builtins (`world.py:17–43`), but `getattr` and class traversal allow escape: `().__class__.__base__.__subclasses__()` → `catch_warnings()._module.__builtins__['open']` read a disposable marker file (`sandbox_escape_read_file=true`). Generated code can read files accessible to the Schema process, including `codex_home/auth.json` in the workdir. |
| **Auth token copied inside agent-readable workdir** | Critical | `CodexCliDriver.__init__` sets `self.codex_home = self.cwd / "codex_home"` (`codex_cli_driver.py:224`), `_seed_default_auth` copies `~/.codex/auth.json` there (`:265–271`), and `read_file`/`find`/`grep` roots include the whole workdir (`tools.py:936–960`). In our trace, `codex_home/auth.json` existed; we removed it before commit. Native prompt tells the model not to read game source, but does not prevent reading auth. |
| **`run_python` / `run_shell` are full shell/network by design** | Critical–High | Tool descriptions explicitly say full filesystem/network (`tools.py:515, 545–549`). `_sandbox_wrap` (`:1394–1415`) uses Landlock on Linux or macOS `sandbox-exec` if available: it denies the repo path and allows only workdir/src, but does **not** deny home directory, network, or `codex_home` (inside workdir). On this host `sandbox-exec` exists; even with it, the agent's shell can access `~/.codex/auth.json`? (outside repo, allowed by profile) and network. Without sandbox backend it prints a warning and runs unconfined. |
| **Game source protection is prompt-only for other agents** | High | ARC game assets are in the repo; default `run_shell` sandbox denies repo reads on macOS/Linux if configured, but tool description relies on instruction ("OFF-LIMITS"). On platforms without Landlock/`sandbox-exec`, no filesystem confinement. |
| **`--jail` is optional and Claude-only** | High for Codex deployments | `solve.py:84–86` errors if `--jail` + `codex-cli`; Codex path runs generated code in the host Python process with only restricted builtins (already escapable). |
| **Model can write/delete files in workdir** | Medium | write/edit/cp/mv/rm are restricted to workdir and protect events/run/sessions/snapshots/.git, but can corrupt/remove its own model/notes and `codex_home` config/auth if not protected (codex_home not in `run_records`). The auth file is not protected against deletion/overwrite either. |
| **No independent verification of action execution** | Medium | Step verification uses the same generated model; no external receipt/guard. In ARC, env state is authoritative readback, so mismatch is detected, but only after executing the action. In general envs our bridge showed the same reactive pattern. |
| **Resource accounting** | Medium | No per-run token/dollar cap in Schema; external account pool only reacts to provider rate limits. Our native sc25 used 17.7M input tokens in 23 turns. |

**Positive security findings:** import whitelist blocks `import os`; `open` is absent from safe builtins; discovery of legal actions is bounded; generated model code has no direct network API in default restricted builtins; `checks.py`-style path checks in tools reject writes outside workdir; events/run records protected from tool writes. These do **not** compensate for the escape and credential-in-workdir issues.

---

## 6. Architecture verdict

Native Schema's architecture is a genuinely interesting **LLM-in-the-loop program induction harness**: the durable artifact is executable code, and every action is tested against that code with a counterexample signal. The harness is not a new inference engine; its intelligence is almost entirely the coding model. It solves the "make world knowledge executable and refutable" problem better than SafeDecisions' fixed adapter, but it does **not** solve: automatic state-schema discovery, uncertainty/completeness reasoning, multi-hypothesis causal identification, proactive falsification, cross-environment transfer, or safe untrusted-code execution.

**Most valuable mechanism to adapt:** the executable world-model + persistent history + per-step prediction check/counterexample loop, but with **pre-execution** safety and independent validation. **Least trustworthy:** treating a backtest-consistent program as certified, and running arbitrary generated model/shell code with copied credentials in the same workdir. See `SCHEMA_INTEGRATION_RECOMMENDATION.md`.
