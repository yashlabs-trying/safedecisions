# Phase 57 — Shared Autumn adapter and matched-pilot signal verdict

## What was implemented and verified
- **Shared adapter:** `phase57/adapter.py` wraps the official `MARACompositeAutumnPlanningServicer` (MARAProtocol `d0d4e925...`), resets official planning worlds with seed1/stacked text, supports public legal actions, replays evaluator-only prefixes to verified-reachable development subgoals, and logs **raw Qwen output, parsed official action, validity/error, interpreter reward and terminal status** without silently replacing invalid output. Model is pinned Qwen2.5-0.5B-Instruct revision `7ae557604adf67be50417f59c2c2f167def9a775`; local M5 16GB MPS, torch2.16/transformers5.27/TRL1.20/peft0.22.
- **Action format/token limit:** long `click 15 15`/`go-to-test` can exceed five tokens (measured max7; click coordinates split digit-by-digit). A compact public code interface was added: `l,r,u,d,n,g,q` and `c<col-letter><row-letter>` with `a=0..u=20`, mapped by the exact parser to official action text. Across all actions tested up to 21×21, **max generated action length = 2 tokens ≤5** (`token_ok=true`). Raw model outputs are still logged; malformed outputs remain invalid, not converted to successful actions.
- **Verified solvable within Qwen limits:** scripted `g,r,d` (compact codes parsed to `go-to-test,right,down`) replayed through the exact parser and official interpreter on development world `7WWW9` (BY4YK), seed1: **official reward 1.0, terminal, 3 steps ≤12-turn cap** (`signal_16x4.json`: `scripted_solvability`). This confirms the task interface and parser can express a complete winning path within the turn/token limits. Prefix states `after_goto_right` (solution `d`) and `after_goto_down` (solution `r`) are verified-reachable one-action development subgoals.

## Measured training signal (16 groups ×4 trajectories)
Sampling on-policy from untouched Qwen with temperature0.9/top_p0.95, max_new_tokens5, exact adapter/parser, paired prefix initial states (8 groups each), fresh official interpreter per sample:

| Metric | Value |
|---|---:|
| Groups | 16 |
| Samples / group | 4 (64 generations total) |
| Mixed-reward groups (both success and failure) | **1 / 16** |
| All-equal-reward groups | **15 / 16** |
| Mean reward | **0.015625** (1/64 positive) |
| Nonzero reward fraction | 1.56% |
| Valid action rate | **11/64 = 17.19%** |
| Real interpreter actions attempted | 11 |
| Rollout wall time | 19.02 s (MPS, including generation/env) |

Raw examples: `['c<4>b<','g<c03<','c<a:0>b','g c10,']` — most outputs are malformed, so `parse_action` logs them invalid (`None`) rather than hiding them. Even with **verified-reachable one-action subgoals**, 15/16 groups have identical rewards and therefore **zero GRPO advantage**. This is direct measured evidence that the starting 0.5B policy + interface has an extremely sparse learning signal before any trainer update.

## Conventional GRPO vs CheapRL status
- **Shared adapter/stage:** implemented; signal measurement completed.
- **Arm B (TRL GRPO):** no valid matched-tree comparison was completed in this session. The measured 15/16 zero-variance groups mean a standard 4-sample GRPO update on these states gets almost no signal; TRL `environment_factory` multi-turn integration and a gradient/loss parity run against CheapRL remain unfinished.
- **Arm D (CheapRL real Autumn):** no Qwen update/evaluation was completed on the shared Autumn adapter; no metric is claimed. The preserved Phase33 reference (different code-option benchmark) remains **negative**: 10/30 → 4/30 after 2 LoRA updates.
- **Arms C/E (simulator-assisted/only):** not run against official Autumn; no simulator-to-official fidelity or imagined-action count exists. Do not claim simulated actions helped.
- **No starting/final trained-policy table can be reported yet beyond the untouched baseline A** from Phase56 (0/3 official planning episodes; this phase's scripted solvability improves only the verifiability of the environment, not policy score).

## Largest measured bottleneck and next intervention
**Largest bottleneck: action-output validity and reward variance.** On 64 real on-policy generations, only 11 were parseable legal actions (17.19%); with 4-sample GRPO groups, 15/16 groups had zero reward variance and zero advantage. Compact codes satisfied ≤5 tokens but the 0.5B model still outputs malformed strings, and one-step subgoals produce only 1 successful trajectory in 64. This bottleneck dominates any CheapRL cache/prefill speedup.

**Next single fix:** constrain action generation with a legal-action grammar/prefix or logit mask (all legal action codes), while keeping raw outputs logged, and evaluate whether valid-action rate and mixed-reward group rate rise on the *same* 16×4 paired states before running B vs C/D/E. If legal rate rises but mixed groups remain near zero, switch to denser verified intermediate goals or shaped official reward; if both rise, freeze one batch and compare TRL vs CheapRL gradients/loss, then train both on matched rollouts and evaluate unassisted held-out planning episodes.

## Reproduction and artifacts
```bash
cd /Users/harshvardhansinghshekhawat/phase56-qwen-cheaprl
MARA_ROOT=/Users/harshvardhansinghshekhawat/autumnbench-pilot \
PYTORCH_ENABLE_MPS_FALLBACK=1 \
/Users/harshvardhansinghshekhawat/autumnbench-pilot/venv/bin/python \
phase57/measure_signal.py
```
Files: `phase57/adapter.py`, `phase57/measure_signal.py`, `reports/phase57-autumn-shared-adapter/signal_16x4.json` (includes scripted solvability, token lengths, every raw output/parsed action/reward, per-group mixed flag). No paid API/inference; no Qwen weights were changed in this phase; no hidden answers/programs read; branch local `research/phase57-autumn-shared-adapter` from `e5f9705`.
