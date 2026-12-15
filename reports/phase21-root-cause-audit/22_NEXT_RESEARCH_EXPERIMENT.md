# 22 — Next Research Experiment

## Single recommended experiment

**Adaptive long/boundary distinguishing experiments + uniqueness/equivalence-class validation certificate for compact latent dynamics.**

### Scope and protocol

- Use the frozen original 27 deterministic hidden + fresh sealed 23 true-hidden envs (and optionally observable controls), same seeds/budgets (100/250/500), frozen ground truth/evaluator; do not modify Phase21 baseline—implement a new diagnostic/prototype branch.
- Implement only:
  1. **Adaptive distinguishing sequence generator:** given current candidate models (including visible-only and competing latent hypotheses), search/generate sequences up to length 8–12 (and beyond for modular cycles) that separate predicted observed outcomes; prefer minimal real-action cost and boundary/cumulative exercises; include snapshots/restore root branching for monotonic-state triggers.
  2. **Trigger extension:** detect potential hidden-state inconsistency without requiring exact same visible state/action repetition (e.g., predicted visible-rule inconsistency across histories under candidate/latent symbolic state or active root-branch probing).
  3. **Validation certificate:** require uniqueness among behaviorally non-equivalent candidates or report behaviorally equivalent class; independent fresh multi-horizon (≥250/1000 strict-open-loop) and boundary/cumulative validation before accepting; rollback/preserve previous model if new candidate fails.
  4. **Certificate/uncertainty engineering (parallel minimal):** fix stale latent-map KeyError, cache latent maps, add content-bound validation status/scope gating and explicit stochastic/UNKNOWN fallback; do not redesign production.
- Metrics: genuine80, strict1000, construction success all envs, held-out accuracy/coverage, silent hallucination, false-SAFE, false latent invention controls, hypothesis checks, targeted experiments, real actions, revisions, CPU/timeouts/errors; report conditional vs end-to-end denominators; freeze prototype before fresh sealed evaluation (build an additional unseen sealed set if possible).

### Expected diagnostic improvement (non-additive caution)

- Eliminates the 7 pass80/fail1000 proxies whose shortest distinguishing sequences are 6–8, plus `mod_ho_gate4` (11); may recover monotonic-counter trigger cases if active root-branch probing added. Under oracle state/update cap 24/27 strict80 and 19/27 strict1000; expanded grammar 25/27,20/27; fixed key/timeout 22/27,15/27. Realistic target: move automatic original E from 20/27/13 to ~24–26/27 strict80 and ~18–20/27 strict1000, and sealed from9/23/6 to ~14–18/23/10–13 without adding templates tuned to benchmarks. False-SAFE validated-latent 111→near0; overall false-SAFE reduction additionally needs non-validated-hidden scope gating (monitor 3,158→115 at coverage75%; tune to keep coverage≥90%).
- It will **not** by itself fix stochastic exact prediction (104 false-SAFE, 0/21 refusals), rich grammar gaps beyond mode clamp, or API targets requiring 3× savings/accumulation; those remain separate.

## Secondary experiments (only if needed after primary)

- **Observed-effect generalization:** contextual arithmetic/clamp/threshold templates with bounded evidence/coverage certificates (targets cnt_bonus/cnt_phase/mode_router; currently oracle A/B 24/27).
- **Sealed representation extension:** delay4, mod6, multi-action mode transitions, mode+counter/flag+delay; evaluate after validation fix to avoid benchmark-specific overfit.
- **Uncertainty/consistency engine:** calibrated stochastic/probabilistic vs UNKNOWN; content-bound certificates, selective reality verification; measure coverage/hallucination tradeoff and whether coverage≥90% can coexist with <0.1% hallucination (likely requires more than a monitor; sample-size/rare-event validation).
