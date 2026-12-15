# 13 — Controlled Diagnostic Experiments

All raw JSONs under `raw/`; scripts under `diagnostics/`; traces under `traces/`. Production code untouched.

## 1. Exact Graph IR injection representability (`raw/diagnostic_representability.json`)

Hand-built oracle specs for 2 environments each of `mod_advance`, `coupled_counters`, `entity_permissions`, `sqlite_unique`. All 8/8 compile to Rust GraphIR and match 1000/1000 transitions per environment (); first error none. Conclusion: execution core can represent/execute these deterministic structured mechanisms at 1000-step open-loop fidelity; failure is not runtime.

## 2. Hidden-state and exposure (`raw/diag_hidden.json`)

Baseline visible single-schedule 2/20 exact (mean 87.3125%), below Phase17-Q two-trajectory 0/20 authoritative. Exposed full latent state 15/20 exact (mean 84.625%); 5 residual failures are rule-synthesis/search (3 UNKNOWN). Bounded visible/action history k2/k4/k8: 0/1/0 success; 17–18 timeouts at k4/k8; observation history k2/k4 1/20.

## 3. Informative-observation intervention (`raw/diag_informative_observations.json`)

1800 targeted transitions passed directly to `synthesize_world_model` (bypassing exploration): exposed full state 5/5 exact (sqlite_unique, threshold_alarm, delayed_visible 100%; entity_permissions 58.8%); visible-only: sqlite_unique/threshold/delayed 100%, entity 58.8%, mod/coupled UNKNOWN (`no expression within bounded class`); hidden_counter visible UNKNOWN contradictory. Separates observation coverage from hypothesis-class weakness.

## 4. Budget scaling (`raw/diag_budget_scaling.json`)

| Env | 250 actions | 600 actions | 1000 actions | Reading |
|---|---:|---:|---:|---|
| sqlite_unique | 40% | 98.8% | 100% | coverage/exploration limited; no error propagation |
| threshold_alarm | 91.2% | 91.2% | 100% | coverage limited |
| entity_permissions | 53.8% | timeout | 92.5% | coverage + bounded synth |
| mod_advance | 85% | 0% | timeout | fresh sampled rules/spurious correlations; not monotonic learnability |
| coupled_counters | 53.8% | 47.5% | timeout | hypothesis/search limited |
| hidden_counter | 95% wrong | 95% wrong | 95% wrong | representation limited; confident wrong regardless of budget |

## 5. Error propagation and verification (`raw/diag_error_propagation.json`, `raw/diag_verification.json`)

First error `(state,action)` exact observed count = 0 for all non-hidden selected failed kinds; hidden_counter observed 4 times yet rule wrong. Single state resync does not repair later errors; direct consequence fraction ~0. Tampered validated rule flips verdict UNSAFE->SAFE while model claims SAFE and reality rejects; RL admits wrong simulation/observed/candidate rewards without collateral verifier.

## 6. Memory (Phase18 retained evidence; not rerun in production)

Worker prototype: repeated/similar 60-env curriculum 89.5->9.9 discovery actions, 4.86s->0.095s, 54->56 complete; memory is efficiency/reuse on same templates. Changed mechanisms fail; no hidden-state fix.
