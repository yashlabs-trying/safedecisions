# 07 — Representability vs Learnability Diagnostics

All oracle interventions below are **diagnostic assistance**; they are not automatic discovery performance.

## Experiment 1 — Perfect mechanism injection (Graph IR representability/execution)

`audit/diag_representability.py` builds exact Graph IR specs manually for two environments each of `mod_advance`, `coupled_counters`, `entity_permissions`, `sqlite_unique` (labels/parameters from manifest; mechanisms implemented with Graph IR `%`, conditionals, comparisons, grounded actions, invariants; no hidden state exposure). All **8/8 compile** and run **80/80 and 1000/1000** exact transitions/rewards/invariants through unchanged Rust engine. Thus:
- Graph IR/executor can faithfully represent and execute all tested failed mechanisms.
- Compilation/runtime is **not** the cause of their discovery failure.
- For hidden state not observable, no flat-observed exact Graph IR can represent hidden history (would need latent variables/state augmentation); exact Graph IR only proves once state/mechanism injected.

## Experiment 2 — Correct state representation, unknown mechanism

`audit/diag_hidden.py`: 20 V2 hidden environments, baseline visible vs diagnostic exposed full internal state (oracle observation; rules still discovered automatically):
- Visible baseline: 0/20 Phase17-Q two-trajectory construction (diagnostic one-schedule 2/20; mean accuracy 87.3%;
- Exposed full latent state: **15/20 exact 80-step (75%)**, mean actions161.3; 5 failures remain due rule synthesis/search (hidden_resource/mode variants with wrong/imprecise rules or UNKNOWN).
- 1800 informative transitions on exposed representative hidden kinds: `hidden_counter_effect`, `hidden_gate`, `hidden_resource`, `hidden_mode`, `hidden_delay` all **5/5 exact 100%**.
So most hidden failures disappear when the correct latent state is provided (state representation bottleneck), and remaining failures are rule synthesis/search.

## Experiment 3 — Correct grammar, unknown rule (cvc5 worker Phase18)

Phase18 cvc5 expanded grammar vs Phase17 baseline on V2 failed families: modular arithmetic mean held-out 37.0% (base no modulo) → **97.75%** (expanded), but fully resolved **1/5**; coupled 84.06% 0/4; permissions95.25% 1/5; SQLite84.5% 0/5. Grammar expansion is not simply a larger manual space containing the exact solution: it improves modular representation substantially but does not solve all environments; modular is expressible in Graph IR (tested) while learner/cvc5 still fail exact generalization on rare swap/equality preconditions. This is a search/grammar-completeness + precondition issue, not Graph IR limitation.

## Experiment 4 — Correct candidate included / hypothesis selection

Diagnostic oracle exact GraphIR models contain correct mechanisms and achieve 100% (8/8 tested). Sparse discovery failed despite correct expression sometimes observed: hidden_counter first error state-action observed 4 times in evidence but model chose spurious SUPPORTED rule; Phase17 DNF/complexity selects small spurious expressions; `QualifiedSimulator` accepts based on metadata/alternatives. With exact candidate injected, success is 100%; with abundant data but candidate grammar incomplete (mod/coupled), success remains 0. The bottleneck is candidate-generation completeness and evidence-based selection/coverage, not absence of any correct answer.

## Experiment 5 — Informative observations (`diag_informative_observations.json`)

1800 random/authorized transitions passed directly to `synthesize_world_model` (no active selection):
- `mod_advance`: UNKNOWN (`effect adv_...:v1 no expression within bounded class`) — expressiveness/hypothesis search
- `coupled_counters`: UNKNOWN (`effect ... v3 no expression within bounded class`) — expression search/grammar
- `entity_permissions`: SUPPORTED, 58.8% — partial coverage/search
- `sqlite_unique`: **100% complete** — observation/exploration bottleneck
- `threshold_alarm`: **100%**; `delayed_visible`: **100%** — observation/exploration
- hidden visible all UNKNOWN contradictory (state abstraction); hidden exposed all 5/5 100% (state + rule)
This separates exploration-limited failures from grammar-limited.

## Experiment 6 — Increased computational budget (`diag_budget_scaling.json`)

Discovery budget 250→600→1000 with timeouts 15/30/60s per representative:
- `mod_advance`: 0%→0%→timeout (grammar/search, not budget)
- `coupled_counters`:53.8%→47.5%→timeout
- `entity_permissions`:53.8%→timeout→92.5% not complete (scale + representation)
- `sqlite_unique`:40.0%→98.8%→**100% exact** (934 actions)
- `threshold_alarm`:91.2%→91.2%→**100% exact** (612 actions)
- `hidden_counter_effect`:95% wrong at every budget (state representation)
Increasing computation alone does not solve grammar/state failures and can time out; it solves observation-limited environments.

## Experiment 7 — Combined diagnostic intervention

- Hidden exposed + informative data: 5/5 representative exact (state + observations)
- State exposed discovery 15/20 without exhaustive data; remaining require rule/search or more probes.
- cvc5 expanded grammar + CEGIS improves modular accuracy but not full exact; V3 combined selector cvc5+Phase17 improves 18-env subset 6→7/18 (Phase18 report), consistent with partial grammar/selection benefit.
- Exact GraphIR + independent execution proves upper bound: if mechanisms/state were given, 1000/1000 fidelity.
