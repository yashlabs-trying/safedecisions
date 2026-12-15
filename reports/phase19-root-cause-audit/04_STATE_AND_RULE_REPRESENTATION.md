# 04 — State and Rule Representation

## State

- `synthesize_world_model` (`phase17/model.py`) builds `var_names=[f"v{i}"]` exactly from length of observed tuple. No hidden, entity, history, or relational structure is introduced.
- Types inferred `bool`, `int`, `real` via `infer_types`; arbitrary/string values return `ValueError` → UnknownModel.
- Derived detection fits each coordinate from all other **next-state** coordinates with a shallow expression (max_depth=1, size≤50, no nested if, verified all evidence); cycles drop variables. This can recover totals/counts/copies, but cannot express state not in observations or complex latent update (e.g. mod phase).
- Hidden environments in V2 already hold internal variables in `V2World` but `observe()` returns only visible prefix; constructor never sees internals. Diagnostic `ExposedWorld` shows full vector.
- Graph IR supports entity types/entity-indexed variables (`src/ir.rs`, `compile.rs`), but constructor never emits entity axes; all variables are global scalar slots and actions are grounded labels.

## Rule language actually generated (`phase17/learner.py`)

- Numeric candidates: observed/small constants; variables/bool indicators; `v±c`, `v*c` (positive c≤16 fitted ratios); pairwise `a+b`, `a-b`, `a*b` distinct vars; affine copies `v+observed_diff`; subset sums up to 4 of numeric+bool-indicator terms (≤10 additive atoms); extended conjunction indicators (`if (a && !b) then 1 else 0`) and pair/triple sums (int target).
- Boolean candidates: bool/neg; conjunction/disjunction of two bool literals; numeric comparisons with small constants; pairwise comparisons; ratio comparisons 2*/3*; pair-sum comparisons; DNF greedy covering up to60 literals/6 terms; depth≤4 decision tree fallback over up to240 predicates (18 branch candidates/node, budget2000).
- Missing from generation: modulo (even though `expr.py` supports `%` and Graph IR/executor support it), division candidate, self-multiplication `x*x`, nonlinear polynomials, entity-indexed slot selection, parameterized actions, relational/all-different/constraint formulas beyond pairwise comparisons, latent variables, history/temporal operators, stochastic distributions, recursive state machines.
- `ExpressionSynthesizer._dedup_features` detects contradictory observations for identical features and returns inconsistent (`fit.fitted=False`) → model unresolved `effect:...:contradictory observations` / UNKNOWN; sparse data can avoid contradictions and accept spurious overfit rules.
- `_candidate_invariant` picks a simple predicate that holds on observed states or `true`; not a proof/complete invariant learner.

## Evidence from diagnostics

- Exact Graph IR injection using `%`, conditional min/caps, multi-slot equality comparisons, entity-like grounded actions compiled and executed **1000/1000** for 2 mod,2 coupled,2 permission,2 sqlite unique representative V2 envs (`diagnostic_representability.json`); representability of Graph IR/executor is not the failure for these.
- Informative 1800 transitive evidence: `sqlite_unique`, `threshold_alarm`, `delayed_visible` exact; `entity_permissions` 58.8%; `mod_advance` and `coupled_counters` UNKNOWN due bounded expression synthesis; hidden visible contradictory UNKNOWN; hidden exposed all five kinds exact100% (`diag_informative_observations.json`).
- Budget scaling: sqlite_unique 0%→98.8% at600→100% at1000 (934 actions); threshold 91.2%→100% at1000; mod 0% timeout; coupled 53.8%/47.5%/timeout; entity53.8%→92.5%; hidden counter unchanged95% (wrong) at all budgets (`diag_budget_scaling.json`).
