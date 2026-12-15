# Phase 21 — Incremental World Construction and Hidden State Discovery

## Executive summary

Phase 21 tested whether an incremental, contradiction-driven constructor can convert "my environment model is wrong" into a learned hidden mechanism. Using the Phase 20 results commit `d0c3713` (frozen Phase 20 implementation `9733750`) as baseline, the experiment adds a compact latent-hypothesis library, automatic state expansion, De Bruijn systematic exploration, contradiction-driven experiments, and an information-gain variant. It evaluates A–E on 36 environments (30 hidden mechanism environments + 6 observable controls; 50% held-out) at real-action budgets 5/10/20/50/100/250/500.

**Bottom line:** Incremental latent generation works in part. At budget 500, Config E automatically constructs validated hidden predictive state for **20/27 deterministic hidden environments (74.1%)** and **10/14 fresh held-out hidden environments (71.4%)** under an 80-step strict-open-loop criterion; Config D reaches 18/27 and 9/14. Under a stricter 1000-step persistence criterion, E drops to 13/27 and 7/14. Baselines A/B/C achieve **0** genuine hidden-state discoveries (they detect contradictions or gate actions, but never construct hidden state). Construction success rises from 6/36 (A/B at budget 500) to 25/36 (E); strict-open-loop 80-step completion rises from 6/36 to 25/36; silent hallucination drops from ~36% to 12.9% at higher useful coverage (93.4%); false-SAFE predictions drop from 7,477 to 3,158. No latent variables are invented on negative controls (0/42). However, 27 D and 27 E runs validated a latent hypothesis that failed held-out fidelity, stochastic environments are not correctly refused as whole models (0/21), 24 runs hit a deferred-candidate KeyError bug, and 10 hit the 2.5 s computational cap. The dominant remaining bottleneck is **hypothesis validation/selection**, not hypothesis generation.

## Key results at a glance

| Metric | A (Phase17) | B (Phase20 falsification) | C (B + incremental) | D (C + latent generation) | E (D + info gain) |
|---|---:|---:|---:|---:|---:|
| Genuine hidden discovery, all budget runs (of 189) | 0 | 0 | 0 | 63 | **64** |
| Genuine hidden discovery, budget 500 (of 27) | 0 | 0 | 0 | 18 | **20** |
| Held-out genuine, budget 500 (of 14) | 0 | 0 | 0 | 9 | **10** |
| Strict 1000-step genuine, budget 500 (of 27) | 0 | 0 | 0 | 12 | **13** |
| Construction success, budget 500 (of 36) | 6 | 6 | 5 | 23 | **25** |
| Strict 80-step complete, budget 500 | 6/36 | 6/36 | 5/36 | 23/36 | **25/36** |
| Strict 1000-step complete, budget 500 | 6/36 | 6/36 | 5/36 | 17/36 | **18/36** |
| Held-out accuracy (1000-step), budget 500 | 54.7% | 58.2% | 46.7% | 78.6% | **81.4%** |
| Useful coverage, budget 500 | 86.1% | 90.7% | 63.9% | 91.6% | **93.4%** |
| Silent hallucination, budget 500 | 36.5% | 35.8% | 26.8% | 14.1% | **12.9%** |
| False-SAFE predictions, budget 500 | 7,477 | 7,846 | 6,164 | 3,485 | **3,158** |
| False latent invention on controls (42 runs) | 0 | 0 | 0 | 0 | 0 |
| Correct whole-model refusal, ambiguous (21 runs) | 14 | 16 | 0 | 0 | 0 |
| Errors (KeyError / timeout), 252 runs | 0 | 0 | 0 | 18 (12/6) | 16 (12/4) |
| Total CPU (all 1,260 runs) | 39.8 s | 20.7 s | 18.6 s | 57.9 s | 73.7 s |

Full benchmark: 1,260 runs in **211.5 s** sequential; CPU only; no runtime LLM calls, no GPU, no paid APIs; peak process RSS ≈56 MB; per-run wall timeout 2.5 s.

## Discovery curve (genuine hidden discovery / 27 deterministic hidden envs)

| Budget | 5 | 10 | 20 | 50 | 100 | 250 | 500 |
|---|---:|---:|---:|---:|---:|---:|---:|
| D | 0 | 0 | 3 | 10 | 15 | **17** | 18 |
| E | 0 | 0 | 3 | 10 | 15 | 16 | **20** |

Successful-discovery median costs (D/E): **18 real actions at budget 20 → 38 at 50 → 54 at 100 → 56–58 at 250 → 59 (D)/70 (E) at 500**; targeted experiments **3 → 4 → 4 → 4–5 → 6**; working model revisions **6 → 7 → 7 → 7 → 8**; hypothesis attempts checked **~408–410 (D/E) / 615 (E at 500)**, almost all cheap logical-filter eliminations. Unsuccessful runs are censored at the budget cap.

## Easiest and hardest mechanisms

- Easiest: delayed effects (4/4 by 100), boolean flags (4/4 by 50), capped hidden counter (from 20), modular counters (3/3 by 500), previous-action dependencies (E 4/4 at 500; D 2/4), flag+counter interactions (2/4 at 100–500).
- Hard: remaining hidden counters (bonus/phase never recognized as missing state; balance times out), remaining internal modes (simpler proxy validated then fails held-out), two interacting-flags cases (KeyError bug/proxy selection), and stochastic ambiguous environments (0 discovery; no correct whole-model refusal).

## Architecture and code

- Branch/worktree: `research/phase21-incremental-latent-discovery` at `/Users/harshvardhansinghshekhawat/phase21-latent`; baseline `d0c3713`; Phase20 frozen implementation `9733750`; Phase19 audit `5704101`; implementation frozen before held-out testing at commit `75b0fa4` (hashes in `evidence/freeze.json` and `raw/freeze.json`).
- New experimental modules: `phase21/worlds.py` (36 envs + black-box adapter), `phase21/hypotheses.py` (compact latent library), `phase21/engine.py` (C/D/E incremental constructor, contradiction detection, state expansion, validation, info-gain selection; A/B delegate to Phase20), `phase21/evaluate.py` (independent strict open-loop 1000-step evaluator), `phase21/run_experiment.py` (runner, cost accounting, censoring, outputs).
- No production `phase17/` or Rust core changes; no benchmark-specific hardcoding in mechanisms; hidden ground truth never exposed to learner; actions/parameters randomized.

## Deliverables

- `INCREMENTAL_CONSTRUCTION_ARCHITECTURE.md` — learning cycle, partial model, milestones, De Bruijn exploration, rollback/validation mechanics.
- `HIDDEN_STATE_DISCOVERY_ALGORITHM.md` — contradiction detection, competing explanations, automatic state expansion, initial/update inference, experiments.
- `HYPOTHESIS_GENERATION.md` — complete family library, candidate counts, filtering, attempt logging.
- `ATTEMPT_EFFICIENCY.md` — hypothesis/environmental/construction attempts separately, censored failure accounting.
- `OBSERVATION_EFFICIENCY.md` — budgets, actions, observations/resets/snapshots, verification cost.
- `COMPARATIVE_BENCHMARK.md` — A–E tables overall/held-out/category, negative controls, D vs E.
- `LONG_HORIZON_RESULTS.md` — strict open-loop horizons 1..1000, final state, persistence.
- `HALLUCINATION_AND_COVERAGE.md` — coverage, silent hallucination, false-SAFE, ambiguous/control analysis.
- `FAILURE_ATLAS.md` — earliest failure taxonomy, budget/category counts, representative traces, implementation defects.
- `COMPUTATIONAL_COST.md` — CPU/wall/memory/timeouts/errors.
- `REMAINING_RESEARCH_PROBLEMS.md` — next narrow problem and concrete fixes.
- `FINAL_VERDICT.md` — direct answers to the 14 executive questions and adoption verdict.
- `raw/` — full 1,260-run results, summaries, compressed every-hypothesis-attempt log, freeze record.
- `traces/` — 11 selected success/failure trace extracts.
- `evidence/` — frozen manifest, freeze hashes, reproduction commands.

## Final verdict (short)

Adopt **D/E experimentally**; **E is slightly preferred at budget 500** (20 vs 18 genuine; held-out 10 vs 9; fewer false-SAFE) but costs more CPU and does not dominate D at 250. Do not deploy to production yet: strengthen hypothesis discrimination/validation (correct proxies currently pass limited fresh tests and fail 1000-step held-out), fix the deferred-candidate KeyError bug, add explicit UNKNOWN/stochasticity gating, and require 1000-step independent validation as part of the certificate. Preserve the generic hypothesis library, De Bruijn exploration, independent evaluator, and complete attempt logs. Committed locally, not pushed; production unchanged.
