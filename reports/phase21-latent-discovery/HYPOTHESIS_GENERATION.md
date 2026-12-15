# Hypothesis Generation

## Purpose

When the observed state cannot explain future behavior, the engine must produce competing hidden-state explanations rather than assuming a hidden counter. All explanations are compact, typed, deterministic predictors generated from the observed action interface; no benchmark id, hidden mechanism name, action name, or category is read by the learner.

## Library families and candidate counts

`phase21/hypotheses.py:generate_hypotheses(labels)` enumerates (in increasing complexity order):

| Family | Representation | Parameters | Candidate count (2/3/4 actions) |
|---|---|---|---:|
| `bool_toggle` | bool flag | toggle action, initial {F,T} | 4 / 6 / 8 |
| `prev_action_flag` | bool previous-action indicator | trigger action, initial {F,T} | 4 / 6 / 8 |
| `bool_set_reset` | bool flag | set true action, set false action, initial | 4 / 12 / 24 |
| `bool_toggle_reset` | bool flag | toggle action, reset action, initial | 4 / 12 / 24 |
| `counter_inc_reset` | unbounded int counter | inc action, reset action, initial 0/1/2 | 6 / 18 / 36 |
| `counter_inc_cap_reset` | capped int counter | cap 2/3/4, inc, reset, initial 0..cap | 24 / 72 / 144 |
| `counter_up_down_cap` | bounded balance | cap 2/3/4, up, down, initial 0..cap | 24 / 72 / 144 |
| `mode_cycle` (also modular counters) | finite mode/mod counter | cycle action, mod K∈2..5, optional reset, initial 0..K−1 | 56 / 126 / 224 |
| `delay_timer` | pending bool + countdown int | start, tick, clear∈{none,action}, delay 1/2/3 | 6 / 36 / 108 |
| `two_flags` | two bool flags | toggle0, toggle1, initial 4 combos | 8 / 24 / 48 |
| `flag_counter` | bool flag + int counter | toggle, inc, counter-reset; initial flag×counter0/1 | (n<3 none) / 24 / 96 |

Totals: **140 / 408 / 864** candidates for 2/3/4 actions. Families cover boolean flags, counters, previous-action dependencies, internal modes, delayed effects, modular cycles, interacting hidden variables (two flags / flag+counter), and resource-like balance. Fundamentally stochastic/unidentifiable behavior is not included as a deterministic latent mechanism; it should be refused/UNKNOWN.

## Generation and filtering pipeline

1. **Logical consistency check (cheap):** for each candidate, compute the latent value at every real-history node by replaying its update expressions along the node tree (accepted actions only). Build augmented features `(observed_before, latent_before, action)`; if two real transitions with identical augmented features have different outcomes, the hypothesis is inconsistent and eliminated immediately. This takes microseconds per candidate and eliminates the majority (e.g., 290/408 candidates at 12 actions in one diagnostic; 380/408 at 50 actions in another).
2. **Fast precondition filter:** candidates that are logically consistent but whose observed action precondition cannot be expressed by a simple literal/conjunction/DNF over visible+latent features are rejected quickly (`precondition_fit_failed:outside_simple_boolean_class`) instead of invoking expensive tree search. This filter prevents >100 s candidate-generation stalls and keeps the benchmark within budget; it covers all simple guards used by the hidden benchmark (boolean literals, comparisons, conjunctions, disjunctions/DNF).
3. **Candidate model fitting (bounded):** for the simplest consistent candidates (4 configured for D and E in the frozen run), observed action rules are synthesized over visible+latent variables using Phase17 bounded synthesis (deduplicated examples, max_depth 4, one candidate each); latent updates use the candidate's explicit expressions. The model is then verified to fit every observed transition exactly (visible+latent state, acceptance, reward, termination, invariants). Failure eliminates the candidate (`fit_failed` / model_does_not_fit_augmented_evidence).
4. **Deferral:** remaining consistent hypotheses are logged as `consistent_deferred` and stored; they can be fitted in later batches if the current candidate pool is eliminated. (The frozen run had a stale latent-map bug when fitting deferred candidates after new nodes were created; this caused 24 KeyError failures on internal-mode/modular/interacting cases. It is documented in `FAILURE_ATLAS.md` and is a bug to fix in the next iteration.)
5. **Competing set:** fitted candidates are kept as competing hypotheses; experiments/refits eliminate them as new evidence arrives. The simplest remaining candidate is tried first for D; E uses information gain among the competing set when more than one remains.

## Initial value and update handling

- Initial latent values are explicit in each candidate and searched as part of the candidate space (booleans 2, counters 0..cap, modes 0..K−1, delay starts (False,0)).
- Updates are deterministic expressions generated from the candidate parameters; examples:
  - boolean toggle: `h0 = !h0` on T;
  - previous action flag: `h0 = True` on T and `False` on all other actions;
  - counter: `h0 = h0+1` on I, `h0=0` on R; capped variant uses `if h0<cap then h0+1 else cap`;
  - mode/mod: `h0 = (h0+1) % K` on A, optional `h0=0` on reset;
  - delay: start sets `(h0=True,h1=D)`; tick computes `(h0=False if h1==1 else h0, max(0,h1−1))`; clear resets both;
  - flag+counter: toggle flag on T, counter+1 on I, counter=0 on R.
- Observed effects dependent on latent state are synthesized from augmented evidence; the hidden benchmark observed effects are simple arithmetic/conditional and are within the bounded grammar once the latent variable is present.
- Two hidden mechanisms with different internal implementations can be behaviorally equivalent; the engine accepts behavioral equivalence on validated sequences, but strict held-out evaluation exposes cases where a simpler proxy is only locally equivalent.

## Preservation of every hypothesis attempt

Every candidate investigated is written as a record in `raw/hypothesis_attempts.jsonl.gz` with:

- `run_id`, `env_id`, `config`, `budget`, `hypothesis_index`, `family`, `params`, `initial`, `name`, `complexity`, `generated_at_action`, `outcome`, `detail`.

Outcome categories: `inconsistent`, `fit_failed`, `consistent_candidate`, `consistent_deferred`, `eliminated_by_evidence`, `eliminated_by_experiment`, `eliminated_by_validation`, `validated` (successful final). Deferred hypotheses that are never fitted are preserved as `consistent_deferred`; a candidate eliminated by later evidence is recorded. Total attempts across all runs: D 77,469; E 78,722.

## What the hypothesis layer achieved and what it missed

- It successfully represented and generated the correct families for boolean flags, capped counter, delayed effects, modular/mode cycles, previous-action flags, and two interacting hidden variables; successful discoveries span 20/27 (E at budget500) of deterministic hidden cases.
- Misses remain for some counters (fundamental same-context conflict not recognized quickly or timeout), two interacting flag cases (KeyError bug / equivalent proxy selection), and mode cases where a simpler counter proxy passes validation but fails long-horizon fidelity.
- The library is still finite (no arbitrary register programs, stochastic models, or nested interactions beyond two variables); the next research step should not simply expand templates but sharpen identifiability/validation and representation selection.
