# Phase 19 — Fundamental Architecture Audit and Root-Cause Discovery

**Branch/worktree:** `research/phase19-fundamental-root-cause-audit` from `8d8bc59` (Phase 18 coordinator), which preserves Phase 15 `1da5337`, Phase 17 `c80d505`, Phase 17-Q `846f330`, and Phase 18 worker/combined commits. Production implementation and Rust core unchanged; no push.

## Executive summary

SafeDecisions is **not blocked by its simulation core**. Exact diagnostic Graph IR specs for four independent failed V2 families (`mod_advance`, `coupled_counters`, `entity_permissions`, `sqlite_unique`) compiled and executed **1000/1000** transitions faithfully through the unchanged Rust engine (8/8 tested environments; 0 first errors). Phase17's rust tests remain 68/68. The failures are in **what predictive state and transition program are constructed from interaction**, not in executing a correct model.

Controlled interventions establish three distinct root causes, not one:

1. **Missing predictive state representation (largest single measured intervention effect).** Hidden-latent environments failed **0/20** in Phase17-Q two-trajectory construction (our diagnostic one-trajectory baseline 2/20). Injecting the true full latent state into the observation tuple (diagnostic oracle, not automatic discovery) raised exact 80-step construction to **15/20 (75%)**; with 1800 informative transitions, 5/5 representative hidden kinds (counter, gate, resource, mode, delay) synthesized exactly. Bounded action/observation history features did **not** solve hidden state (0–1/20, with 17–18/20 synthesis timeouts at k=4/8). Sparse discovery also returned confidently wrong `SUPPORTED_WITHIN_SCOPE` models rather than UNKNOWN; with abundant visible observations, hidden worlds often correctly returned UNKNOWN due contradictory observations. Therefore the dominant hidden failure is **inability to introduce/represent latent predictive state**; recognizing insufficiency is secondary, and latent update learning is largely solvable when state is exposed (15/20 by discovery; 5/5 informative synthesis; exact hidden arithmetic counter learned when exposed).
2. **Rule/hypothesis-generation expressiveness and search, independent of data.** With 1800 informative transitions supplied directly to `synthesize_world_model`, `sqlite_unique`, `threshold_alarm`, and `delayed_visible` synthesized exactly (80/80); `entity_permissions` reached 58.8%; but `mod_advance` and `coupled_counters` still returned UNKNOWN (`no expression within bounded class`). More discovery budget (600–1000 actions/60s) solved `sqlite_unique` (100% at 934 actions) and `threshold_alarm` (100% at 612) but not `mod_advance`/`coupled_counters` (0%/47.5%, or timeouts). cvc5 expanded grammar raised modular held-out accuracy from 37% to 97.75% but fully resolved only 1/5; SQLite/permission/coupled remained partial. This isolates a **candidate-generation completeness and hypothesis-selection** problem over a flat scalar expression grammar (no modulo-generation primitive, no self-nonlinear terms, no entity-indexed/relational templates, shallow depth/candidate caps), not merely insufficient observations.
3. **Experimentation/observation coverage.** For six failed representatives, the first divergent state-action pair was **never observed in discovery evidence** (exact_state_action_observed=0 for mod, coupled, entity, sqlite, threshold, delayed; 4 occurrences only for hidden_counter). Larger budgets/informative data solved SQLite/threshold/delayed; first-error evidence coverage and error-propagation traces show local rule errors appear on unvisited/uninformative states, not through numerical chaos. First error does not propagate: resynchronizing state at the first error does not restore correctness (downstream error fraction explained as direct consequence ≈0 for 6/7 failing cases).
4. **Verification is circular and certificate-free.** Validated resource_gate model content hash changed while rule id, evidence ids, validation scope, version and `metadata["validated"]` stayed unchanged; mutated model received verdict **SAFE** while reality rejected the action. Without caller-supplied verifier, RL admission accepted wrong reward/full simulation/candidate predictions (class 2). This is an engineering defect in certificate binding/verifier contract, fixable independently.

## What actually executes in production

Construction path: `Interactions` (`phase17/interaction.py`) → `Evaluator`/`Explorer` (`exploration.py`) → `synthesize_world_model` (`model.py` + `learner.py`) → `discover_environment` refinement loop (`discovery.py`) → optional `compile_graph_ir` and unchanged Rust core. `adapters.py`, `hypotheses.py` (manager), `drift.py`, `transfer.py`, `rl.py`, `evidence.py` exposure and `uncertainty.py` are implemented but **not integrated into `discover_environment`** (except evidence recording internal to discovery; `QualifiedSimulator` is an external qualification wrapper). Phase 18 worker mechanisms are experimental branches only; production has no persistent memory and no learned adapter library. Details in `01_CURRENT_SYSTEM_ARCHITECTURE.md`.

## Narrowest highest-impact research problem

**Given a finite action–observation history from a deterministic environment whose observable state is a flat typed tuple, construct the smallest predictive state representation (a finite set of latent typed variables/registers with deterministic update functions) that partitions histories into behaviorally equivalent future-prediction classes, and learn the observable transition rules jointly with the latent update rules under a bounded interaction budget, returning UNKNOWN when the observation budget cannot distinguish candidate latent representations.**

This is **not** merely "add hidden-state features" or "use history": our diagnostics show fixed bounded history features fail and cause synthesis timeouts, while exposing exact latent state recovers 15/20 hidden cases and informative evidence makes hidden update rules synthesizable. The problem combines (a) deciding that observed state is insufficient, (b) selecting the minimal latent abstraction, (c) inferring its update/observation relationship, and (d) composing it with visible rules. A second independent research problem—complete bounded generation/search of compact arithmetic/relational rule programs—is required for fully observed modular/coupled worlds (see `16_NARROWEST_RESEARCH_PROBLEM.md` and `15_PRIMARY_BOTTLENECK_RANKING.md` for ranking and second priority).

## Measured baseline and controlled intervention summary

| Case | Baseline | Diagnostic intervention | Result |
|---|---:|---|---|
| V2 construction | 56/120 (46.7%) | exact Graph IR oracle (not discovery) | 8/8 tested failed envs 1000/1000 execution |
| V2 strict open-loop 80 | 57/120 (47.5%) | informative 1800 transitions (diagnostic) | sqlite_unique/threshold/delayed exact; mod/coupled UNKNOWN |
| Hidden latent-state construction | 0/20 Phase17-Q (2/20 diagnostic single schedule) | expose full latent state (oracle) | 15/20 (75%) exact 80-step; 5/5 informative exposed exact |
| Hidden state 20 with history k=2/4/8 actions | — | learned rules on augmented history state | 0–1/20, many synthesis timeouts (17–18 at k=4/8) |
| Modulo arithmetic | 0/5 | cvc5 expanded SyGuS (Phase18) | 1/5 fully resolved; 97.75% mean held-out |
| Coupled counters | 0/4 | cvc5 / informative Phase17 | cvc5 0/4 resolved; Phase17 informative UNKNOWN |
| SQLite UNIQUE | 0/5 | informative 1800 / budget 1000 | 100% at 1800 informative; 100% at 934 discovery actions |
| Threshold alarm / delayed visible | baseline partial | informative 1800 | 100% exact each representative |
| First-error evidence | — | evidence coverage of first divergence | exact state-action not observed for 6/8 failing reps; resync does not fix propagation |
| Verification | — | mutate validated rule content | verdict SAFE vs reality reject; certificate fields unchanged |

## Causal failure hierarchy (summary)

`Poor open-loop/80-step fidelity` ← local learned transition errors (not numerical propagation) ← (i) hidden variables absent from state (20/20 hidden + 5/5 step-change hidden; 25 V2 failures), (ii) rule grammar/hypothesis search missing modulo/nonlinear/relational/entity/coupled forms (mod5 + coupled4 + square3 + counter4 + partial entity5, ≥16), (iii) uninformed exploration/data coverage (sqlite5 + threshold3 + delayed1 + entity5 + rare1, ~15; solved by informative/longer budgets), (iv) fundamental unidentifiability for deterministic modeling of stochastic observations (5/5 stochastic), (v) computational timeouts (git2, some high-budget failures), (vi) verification certificate circularity (can make any of the above falsely trusted). Counts overlap; see `14_CAUSAL_HIERARCHY_OF_FAILURES.md` and `15_PRIMARY_BOTTLENECK_RANKING.md`.

## Final verdict

- Existing simulation core: **GO** (unchanged, faithful on exact injected mechanisms 1000/1000, 68/68 tests).
- The current discovery architecture is not one missing feature: it combines a **flat fully observed Markov-state assumption** with an **incomplete bounded expression grammar/search** and **uncalibrated experimentation**.
- Highest-priority narrow research problem: **bounded latent predictive-state construction/induction under partial observability** (problem statement and success criterion in `16_NARROWEST_RESEARCH_PROBLEM.md`). Second independent problem: **complete compositional rule-program hypothesis generation/search with reliable observational identifiability**.
- Verification certificate binding and independent-verifier enforcement are immediate engineering fixes, not research.
- API V1 remains **NO GO**; solving latent predictive-state alone would not reach API V1 without also addressing rule synthesis/search, observation coverage, and verification.

All raw results, diagnostic scripts, traces, seeds, and reproductions are in this directory (`raw/`, `traces/`, `diagnostics/`, `evidence/`).
