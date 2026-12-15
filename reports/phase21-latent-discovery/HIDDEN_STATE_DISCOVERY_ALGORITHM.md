# Hidden-State Discovery Algorithm

## Contradiction detection

For every real transition `(observed_before, action, accepted, observed_after, reward, terminated, invariants)` the engine:

1. Predicts with the current working model (visible-only or adopted latent model), using the model's own state estimate; a rejection is a valid prediction, not abstention.
2. Records a contradiction when prediction differs from reality (`first_contradiction_action`, contradiction trace, counterexample count).
3. Detects same-observed-context conflict when two transitions share `(observed_before, action)` but have different `(accepted, observed_after, reward, terminated, invariants)`. This is the explicit need-for-hidden-state signal (`need_state_recognized_action`).
4. Treats a repeated/contradictory context as a hypothesis-generation trigger only after a warm-up (min(45, max(8, budget/2)) actions), so the candidate search is not run on one or two observations.

Illustrative evidence from the benchmark: action X at observed state A gives B, B, C; the engine keeps the observed state fixed and asks whether observations are Markov. It generates and tests competing explanations rather than assuming a hidden counter.

## Competing explanation library

Generic families (no benchmark id/action-name/category hardcoding; randomized labels are just strings):

1. **Boolean toggle** (`bool_toggle`): one bool, toggled by action T; initial False/True.
2. **Previous-action dependency** (`prev_action_flag`): one bool, updated to `True` iff the accepted action is trigger T; initial False/True.
3. **Boolean set/reset** (`bool_set_reset`): set True on A, False on B.
4. **Boolean toggle/reset** (`bool_toggle_reset`): toggle on T, reset False on R.
5. **Hidden counter** (`counter_inc_reset`): increment on I, reset on R; initial 0/1/2.
6. **Capped hidden counter** (`counter_inc_cap_reset`): increment capped C, reset on R; C∈{2,3,4}; initial 0..C.
7. **Up/down hidden balance** (`counter_up_down_cap`): capped up on U, down (floor 0) on D; C∈{2,3,4}; initial 0..C.
8. **Internal operational mode / modular counter** (`mode_cycle`): action A cycles mod K, optional reset action; K∈{2,3,4,5}; initial 0..K−1.
9. **Delayed effect** (`delay_timer`): latent pending bool + countdown timer int; start S sets pending/timer=D, tick T decrements and clears pending at 0, optional clear action; D∈{1,2,3}; initial (False,0).
10. **Two interacting flags** (`two_flags`): independent toggles T0/T1; initial 4 combinations.
11. **Flag + counter interaction** (`flag_counter`): toggle T, increment I, reset counter R; initial flag bool + counter 0/1.

Candidate counts: 140 (2 actions), 408 (3 actions), 864 (4 actions). The engine generates the whole list in complexity order, but only fits full models for the simplest few consistent candidates per batch; remaining consistent hypotheses are deferred.

## Automatic state expansion and inference

For a candidate hypothesis H:

- **Initial value:** enumerated as part of H (e.g., bool False/True, counter 0..C, mode 0..K−1). If multiple initial values are consistent with evidence, they remain competing candidates until an experiment separates them.
- **Which actions modify state:** H assigns deterministic update expressions per action label; actions not referenced leave the latent variable unchanged.
- **How state changes:** explicit typed AST expressions (e.g., toggle `!h`, `h+1`, capped increment via if, `(h+1)%K`, timer decrement). These are part of the candidate and are learned by selecting a hypothesis from the generic library, not by copying ground truth.
- **How latent state influences observations:** observed action preconditions/effects are synthesized over the augmented state `(observed variables + candidate latent variables)` using the Phase17 bounded expression learner plus a fast exact boolean-expression filter for preconditions. Latent variables may appear in preconditions (e.g., `h>0`, `h==gate`, `f`) and in visible effects (e.g., `v+1`, `v+h`, conditional signal update).
- **State expansion:** latent variables are introduced only when a same-context contradiction is recognized (D/E), or after a candidate has been selected/validated. Existing action rules for the observed variables are preserved/refit only as needed; the full environment is not rebuilt on every contradiction.

## Forward simulation / predictive state

- During discovery, a hypothesis assigns latent values to every real-history node by simulating its update expressions along the node's action history (applying updates only for accepted actions). Predictions from a node use this latent estimate, never hidden environment state.
- After adoption, `LearnedWorldModel` is extended with latent variables and explicit effects; its `step()` carries the latent state forward, updates it on accepted actions, and recomputes observed outputs. No resynchronization occurs.
- Final models can be serialized to Graph IR via `compile_graph_ir()` (latent variables become state/derived variables with expressions; `graph_ir_compilable` recorded per run). Execution in this experiment used the documented Phase17 Python `LearnedWorldModel` representation; the Rust core was not modified/rebuilt.

## Experiments and hypothesis elimination

Two candidate-selection modes are compared:

- **D (targeted, no information-gain):** among competing consistent candidates, choose the first/shortest alternating action sequence that produces different predicted outcome signatures; execute it against the real environment; add transitions; refit candidates on all evidence; eliminate those that cannot fit.
- **E (information-guided):** compute each candidate model's predicted outcome signature for unexecuted generic sequences; choose the sequence maximizing expected hypothesis-elimination information gain per real action (`H(prior) − E[H(post)]` / sequence length), execute it; same refit/elimination. When only one candidate remains, choose a fresh sequence where its prediction differs from the visible-only model.

Validation of a surviving candidate uses up to three fresh sequences not previously observed from root; candidate model is frozen during the suite. If it matches all, the evidence is added, candidates refitted, and the candidate adopted if it still fits. A candidate that fails is refuted by consistency/refit; if it still fits all evidence it may be retested later. This preserves competing hypotheses until evidence distinguishes them, **but** the generic short validation suite can be insufficiently discriminating: 27 D and 27 E validated-latent runs (all budgets) failed held-out fidelity, and only 13/20 E budget-500 80-step discoveries persisted to 1000 steps.

## Initial-state inference quality and heterogeneity

- Boolean/counter/mode initial values are enumerated; successful discoveries infer the correct initial value/state trajectory in the benchmark (e.g., previous-action initial False/True, mode/counter initial 0, delay pending=False/timer=0).
- If initial state cannot be inferred uniquely, candidates remain competing; if no experiment distinguishes them by budget, the run is censored/UNKNOWN rather than claiming discovery.
- Nothing in the engine assumes every contradiction is a counter: boolean, previous-action, mode, delay, modular and interacting explanations compete in one library.

## What counts as genuine discovery in this phase

A run is counted successful only if:

1. The final model automatically introduced ≥1 latent variable (no manual environment-specific rules).
2. The latent hypothesis passed independent fresh validation during discovery.
3. Strict open-loop predictions on an independent unseen 1000-step held-out action sequence are emitted and exact for the first 80 steps (primary); we separately report stricter 1000-step complete.

No manual hidden variable, environment-specific rule, or held-out evaluation feedback is used by the learner. Detection alone (contradiction/UNKNOWN/abstention) is never counted as discovery.
