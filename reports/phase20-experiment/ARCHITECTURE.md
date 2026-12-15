# Phase 20 Architecture

## Isolation and provenance

- Worktree: `/Users/harshvardhansinghshekhawat/phase20-adversarial`
- Branch: `research/phase20-adversarial-world-construction`
- Implementation baseline: Phase 17 commit `c80d505`.
- Root-cause audit read: Phase 19 commit `5704101` (`reports/phase19-root-cause-audit/`).
- Frozen implementation/benchmark commit: `973375030d9c8603d80e5d0bfcfb5b7e0278bed0` (`9733750`). File hashes are recorded in `raw/freeze.json`.
- Production `phase17/` and the Rust core were not modified. All experiment code is in new `phase20/` modules.
- No runtime LLM calls, no GPU, no paid APIs, no benchmark-specific hardcoding in mechanisms. Mechanisms receive only actions, observations, snapshots/restore and Phase17 evidence/model artifacts; env id/category/split/kind are used only by the benchmark harness for held-out evaluation and aggregation.

## Controlled benchmark

24 deterministic environments: 6 per category, 3 dev and 3 held-out mechanisms per category (12/24 = 50% held-out):

| Category | Dev (3) | Fresh held-out (3) |
|---|---|---|
| `familiar_structure` | counter/toggle/reset; door key/unlock/open; switch/light | energy/active gate; latches/count; grid counter/zero |
| `unfamiliar_mechanisms` | modulo advance/swap; coupled counters; self-square | two-entity permission relations; threshold alarm with latch; unique-slot insertion |
| `hidden_latent` | hidden counter bonus; hidden gate; hidden mode router | hidden resource/energy; hidden delay timer; hidden parity precondition |
| `interacting_rules` | key/unlock/open/drop sequence; energy→ore→ingot production; cascading gears | wood/stone→tool→house craft; heater/cooler alarm climate; multi-stage token→card→power→door |

- Every world has a full state; hidden worlds expose only an observed prefix. The black-box adapter snapshots full state for fair exploration but `execute()` returns only the observed state. Metadata exposes only capabilities and action count.
- Reward is a small integer goal indicator; termination is always false; invariants are empty. Evaluation checks acceptance, observed state, reward, termination and invariants.
- Manifest: `phase20/benchmark_manifest.json` (`n_actions`, `n_observed`, `n_full` per env).

## Four configurations (same action budget)

All configurations are capped by the same real-action budget: **10, 25, 50, 100**. The budget counts actual environment `execute()` calls during discovery. Evaluation real actions are separate verification cost.

### A — Existing Phase17 simulator

Calls `phase17.discovery.discover_environment` directly with `action_budget=B`, hybrid exploration on `floor(B/2)` actions, then its existing CEGIS loop (alternative-disagreement probes + random truth-resynchronized trajectory validation) for the remaining budget. A returns no predictions when the Phase17 model status is `UNKNOWN` or is an `UnknownModel`.

### B — Aggressive rule falsification

Same `floor(B/2)` hybrid exploration as A, then the entire post-exploration budget is spent on falsification. Every learned rule is treated as an unverified hypothesis.

- Candidate probes are prioritized from the model's AST/state evidence: alternative-expression disagreement states, untried state-action pairs, boundary values around AST constants (`c-1,c,c+1`, zero/one), and repeated-action sequences to test caps/exceptions/counter effects.
- Each probe executes a real action and adds the actual transition to the immutable `EvidenceStore`; predicted vs observed accepted/state/reward/terminated/invariants mismatches are recorded as contradictions.
- After probes, the model is re-synthesized from all evidence (re-evaluating previously accepted rules against the new evidence).
- Final per-action status: `SURVIVED` only if the action has observed transitions, no unresolved synthesis for it, and the final model matches all observed evidence for it; otherwise `INSUFFICIENT` or `CONTRADICTED`. `GatedModel` emits predictions only for `SURVIVED` actions; predicted rejections (`error="precondition false"`) are valid emissions, not abstentions.

### C — B plus cross-rule interrogation

Same 50% exploration. Post-exploration budget is split by largest-remainder allocation: **50% falsification, 50% cross-rule interrogation**.

- Builds a dependency graph over actions from expressions: action effects feeding other actions' read variables, shared writes, shared reads, and derived-rule inputs.
- Tests dependency pairs in both action orders and compositions (`[a,b]`, `[b,a]`, `[a,a,b]`, `[a,b,a]`) from snapshots, comparing model open-loop predictions to real sequences; never resynchronizes model state.
- Multi-context challenge: when the same visible state was reached under multiple full snapshots (different history/hidden context), executes the same action from each context and records mismatches. This challenges whether additional state variables are required.
- Re-synthesizes after contradictions, reevaluating previously accepted rules.

### D — C plus whole-environment adversarial testing

Same 50% exploration. Post-exploration budget split **40% falsification, 30% cross-rule, 30% whole-environment**.

- Whole-environment stage builds stress sequences from generic policy/model structure: repeated actions, reverse/alternating/cyclic unusual sequences, dependency cascades, random unusual action patterns, and the longest available independent strict-open-loop trajectory from the initial observation.
- Every real trajectory step is compared to the raw model's open-loop prediction (model state never resynchronized) and added as real evidence. `long_trajectory` records executed steps, verified prefix, first mismatch and mismatches.
- Final model is re-synthesized and gated with the same rule-status policy as B/C.

## Budget and cost separation

- Discovery action budget = `execute()` calls during construction only; actual actions used are logged (may be below cap if candidate probes are exhausted).
- `observations` counts explicit `observe()` calls; `resets` counts resets (one per discovery initialization); snapshots/restores/log metadata queries are counted separately by `phase17.interaction.Counters`.
- Stage actions are logged separately: `exploration`, `falsification`, `cross_rule`, `whole_environment`, `baseline_refinement`.
- Evaluation: every run is tested on three independent fresh-world 80-step action schedules (240 evaluation action executions and 240 state queries per run; 92,160 verification actions total across 384 runs, excluded from discovery budget). Schedules are identical for all configurations and budgets.
  - Resynchronized evaluation: one-step prediction conditioned on truth observed state; two trajectories (160 transitions) determine held-out transition accuracy and construction success.
  - Strict open-loop evaluation: third trajectory; model state advances only from its own prediction, never from reality. Reported at horizons 10/40/80.
- CPU: `time.process_time()`; wall: `time.perf_counter()`; memory: per-run `tracemalloc` peak. Total recorded CPU 205.35 s and wall 205.5 s for 384 runs; maximum per-run peak allocation 2.45 MB.

## Metrics

- **Construction success (primary, usable):** `LearnedWorldModel`, base status not `UNKNOWN`, no unresolved components, and gated predictions are emitted and exact (acceptance/state/reward/terminated/invariants) on both independent 80-step resynchronized evaluation trajectories. Blanket refusal therefore scores 0.
- **Raw construction success:** same criterion ignoring the gate (Phase17-style comparison).
- **Held-out transition accuracy:** exact transitions / 160.
- **Useful prediction coverage:** emitted gated predictions / 160.
- **Precision / silent hallucination:** exact/emitted and wrong/emitted. Accepted-only accuracy is also preserved.
- **Strict open-loop accuracy at 10/40/80:** exact steps / steps within horizon; complete counts also in raw summaries.
- **Incorrect rules detected:** distinct action labels with at least one real-probe contradiction.
- **Correct rules incorrectly rejected:** gated non-`SURVIVED` action whose ungated learned model is exact on all its evaluation occurrences (same visible actions; 0 observed).
- **Hidden state:** `hidden_state_discovered` is false/zero for all configurations (no latent variables are added); `hidden_insufficiency_detected` records contradiction/UNKNOWN/gating evidence for hidden envs.
- All refusal envs, hallucinating envs, rule-status breakdown, contradictions, probe logs, learned rules and traces are preserved in `raw/phase20_results.json` and `traces/`.
