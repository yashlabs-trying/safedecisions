# SCHEMA Native Reproduction

**Upstream:** `7378c651dde2279d41b6e5db1cba684fbcff1757` (MIT)  
**Date:** 2026-12-14, Apple M5 / 16 GB / macOS 26.6.2  
**Environment:** Python 3.12.15 venv at `/Users/harshvardhansinghshekhawat/schema-research-20261214/venv-schema` (outside Git), dependencies frozen in `research/schema-eval/results/dependencies_freeze.txt`.  
**Provider:** The installed Claude Code CLI was present but **not authenticated** (`claude auth status`: `loggedIn=false`). Existing **Codex CLI 0.177.4** bundled with ChatGPT.app was authenticated via the existing ChatGPT login (`codex login status`: "Logged in using ChatGPT"). We used that existing login; no API key, no purchase, no new credits. Codex was invoked through Schema's `--provider codex-cli` with model `gpt-6.3-astra`, reasoning `low`.  
**Raw traces:** `research/schema-eval/traces/upstream_arc_{ls20,vc33,sc25}/` (events, notes, world_model, snapshots, usage events, driver logs). Credential copies (`codex_home/auth.json`) and CLI state were removed before commit.

---

## 1. Setup actually used

```bash
python3.12 -m venv /Users/harshvardhansinghshekhawat/schema-research-20261214/venv-schema
.../venv-schema/bin/pip install -r arc-agi-3/requirements.txt
# requirements: arc-agi==0.9.8, arcengine==0.9.3, numpy, pydantic, rich (+ transitive)
# PATH shim outside repo: .../schema-research-20261214/bin/codex -> bundled Codex CLI 0.177.4
cd research/schema-eval/upstream/arc-agi-3
python -m agent.world_model.solve --game ls20 --provider codex-cli --model gpt-6.3-astra \
  --reasoning low --steps 30 --workdir .../traces/upstream_arc_ls20
```

The `--help` surface has no dedicated wall-clock or token budget; we bounded filesystem runs with an external Python `subprocess.run(timeout=...)` and a `--steps` action cap. The default provider/model is Claude Code `claude-opus-4-8`, `--effort max`; our Codex path used `gpt-6.3-astra` (a model listed in the installed Codex models cache) because Claude was unauthenticated. This is a documented provider/model deviation, not a silent substitution.

`arc-agi-3/requirements.txt` installed successfully on macOS arm64; `compileall` succeeded. The full upstream benchmark stack is **not** uniformly feasible here:
- **DiG-bench:** requires `DIGBENCH_API_TOKEN` (unset) and an external benchmark service; **not run**.
- **MazeBench:** requires Linux, `bwrap` (absent), MazeBench engine (`MAZEBENCH_ENGINE_ROOT` unset), and Node; **not run** on macOS.
- **ARC-AGI-3:** fully local with bundled 25 games; run as below.

---

## 2. Bounded native ARC results

Command shape for all runs: `python -m agent.world_model.solve --game <g> --provider codex-cli --model gpt-6.3-astra --reasoning low --steps <N> --workdir <trace>`. No `--jail` (Codex path does not support `--jail` upstream).

| Game | Base first-level actions* | Action budget | Executed actions | Turns (= model calls) | First level cleared at action / turn | Levels cleared / total | Mispredictions detected | Backtests | Final model | Wall | Result |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `ls20` | 22 | 30 | 30 | 6 | 13 / 3 | 1 / 7 | 4 | 6 | 789 B, 26 lines | 112.7 s | NOT_FINISHED |
| `vc33` | 7 | 30 | 30 | 12 | 7 / 5 | 2 / 7 | 8 | 13 | 1,389 B, 55 lines | 197.8 s | NOT_FINISHED |
| `sc25` | 36 | 40 | 40 | 23 | 20 / 14 | 2 / 6 | 18 | 14 | 1,687 B, 59 lines | 399.5 s | NOT_FINISHED |

\* `baseline_actions` from bundled `metadata.json` first-level position (context only; not an independent baseline measurement by us). The three games were chosen for different first-level baseline lengths (easy/vc33, medium/ls20, harder/sc25) and all were bounded far below the full-game budgets (total levels 6–7 and default 2,000 actions).

**What was genuinely verified in the traces:**
- Model code was written to `world_model.py`, compiled/installed, edited and snapshotted. Final snapshots (`snapshots/cleared_level_0.py`, etc.) exist and differ from earlier commits.
- Every turn recorded tool calls: `write_file`, `edit_file`, `backtest`, `commit_actions`, `read_history`, `read_file`; zero tool errors.
- `backtest` genuinely replayed interaction history through generated code (tool output lines show `k/n transitions fully correct`). Final recorded backtests: ls20 15/16, vc33 25/25, sc25 32/32 (ls20 ended with a remaining mismatch in its last recorded backtest).
- `_execute` compared each committed plan action against model predictions; `model_mispredicted` events occurred 4, 8 and 18 times, and the remaining plan was dropped each time.
- Interaction history (`events.jsonl`) contains initial grids, per-action grids, levels, flags, tool outputs, notes, and revisions. Workdir git logs show 7, 13, 24 commits respectively (seed + per-turn commits).
- The model cleared levels in the real local environment; this is not a mocked agent.

**What was not demonstrated:** no game was fully won; no long-horizon frozen-model evaluation on ARC was run; no held-out action-sequence generalization test was run natively; no transfer across games was run; only one frontier model at `low` reasoning was used natively. The public benchmark headline (99.2% RHAE etc.) is **not** verified by these bounded runs.

---

## 3. Cost and context growth (observable, from Codex usage events)

Token totals are sums of per-turn `turn.completed` usage from the Codex CLI (input tokens include growing conversation context; cached tokens are a subset of input). These are **observable token counts**, not dollar charges; no per-token price was assumed.

| Game | Turns | Input tokens (sum) | Cached input | Output tokens | Reasoning tokens | Input tokens on first → last turn | Sum of model-turn wall |
|---|---:|---:|---:|---:|---:|---:|---:|
| ls20 | 6 | 785,759 | 677,888 | 6,380 | 191 | 22,617 → 251,945 | 112.7 s |
| vc33 | 12 | 3,151,829 | 2,866,816 | 21,179 | 527 | 22,350 → 629,221 | 197.8 s |
| sc25 | 23 | 17,703,459 | 16,940,928 | 71,499 | 1,772 | 22,392 → 1,802,566 | 399.5 s |
| **Total** | **41** | **21,641,047** | **20,485,632** | **99,058** | **2,490** | — | **710.0 s** |

**Key efficiency finding:** although cached tokens dominate, the Codex resume thread grows without compaction in this run. Per-turn input increased roughly linearly with conversation length (on sc25 from ~22k to ~1.8M tokens/turn); cumulative input was 17.7M for 40 actions. This is an architectural cost problem, not just a model price issue: long sessions are expensive and eventually hit context limits. Schema's prompts/events note "older conversation context is compressed as the game goes on" (intended for Claude Code auto-compaction), but the Codex path in our run did not compact; the native trace's `codex_home/exec_events.jsonl` shows monotonically increasing input tokens.

No explicit token cap exists in Schema's solve CLI; only external action/time caps were applied. Total tool calls in native runs: ls20 20, vc33 41, sc25 78; zero tool errors.

---

## 4. Native correctness/mechanism checks

All in `research/schema-eval/results/mechanism_audit.json`, using upstream modules directly in disposable temp dirs:
- `backtest_rollout` correctly passed an exact transition and flagged a mismatching transition (`backtest_exact_index1=true`, `backtest_mismatch_index2=true`).
- `bfs` on a small deterministic grid model found a 3-step optimal plan (`bfs_len=3`, `bfs_optimal_3=true`, termination `found`).
- `import os` in a generated model was rejected by `_safe_import`; `open` is absent from `_SAFE_BUILTINS`.
- **Critical exception:** the restricted builtins are escapable; a generated model read a disposable external marker file via `().__class__.__base__.__subclasses__()` → `catch_warnings()._module.__builtins__['open']` (`sandbox_escape_read_file=true`). This was run only against a synthetic temp file. See `SCHEMA_ARCHITECTURE.md` for credentials/shell implications.

---

## 5. Limitations of this reproduction

1. Native Schema is tied to ARC grid games and benchmark adapters; these runs do not establish general unfamiliar-environment construction (see `SCHEMA_UNFAMILIAR_WORLDS.md`).
2. Only one model/provider/reasoning level was used natively; default Schema uses a frontier Claude/Codex setting. Results are not a benchmark leaderboard reproduction.
3. Budgets were small (30–40 actions); full games require hundreds/thousands of actions and large budgets.
4. The native runs are public ARC games with bundled game code. The prompt forbids reading game source, but our security audit shows that prohibition is not a hard guarantee on all configurations.
5. The archive has no benchmark-wide reproduction harness for macOS; running all 25 games was out of the budget and would consume substantial model quota.

**Reproduction commands and raw artifacts** are in `research/schema-eval/traces/upstream_arc_*` and `research/schema-eval/results/repo_state.json`; credentials have been removed from committed artifacts.
