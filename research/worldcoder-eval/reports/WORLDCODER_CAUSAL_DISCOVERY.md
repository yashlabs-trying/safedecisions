# Test C — Causal Rule Discovery, Counterfactuals and Ambiguity

## 1. Causal world suite (16 worlds: 8 mechanisms × 2 variants)

Mechanisms: conditional action effects; hidden preconditions; delayed consequences; counters/thresholds; action sequences with interacting effects; hidden common causes; identical observations with different hidden states; previously unseen combinations of known mechanisms. Observations expose only visible fields; hidden variables stay inside the environment. Training action subsets were deliberately limited so competing explanations remain consistent.

## 2. Deterministic hypothesis-elimination and counterfactual analysis

We enumerate competing causal hypothesis families per category (thresholds 1–7, delays 0–5, conditional vs always-toggle, key-precondition vs always, sequence order variants, common cause vs a→b vs b→a, deterministic output candidates, 18 combined gate/delay/threshold combinations), check which fit the observed training rows exactly, and search for the minimal distinguishing intervention sequence.

| Category | Train obs | Consistent hypotheses | Consistent hypotheses (first listed) | Minimal distinguishing sequence | Counterfactual accuracy of competing candidates |
|---|---:|---:|---|---|---|
| conditional_effect | 5 | 2/2 | ['conditional_gate', 'always_toggle'] | 1 ['toggle_x'] | always_toggle=75.0%, conditional_gate=100.0% |
| hidden_precondition | 4 | 2/2 | ['hidden_key_precondition', 'always_toggle'] | 1 ['toggle'] | always_toggle=77.5%, hidden_key_precondition=90.0% |
| delayed_consequence | 4 | 4/6 | ['delay_2', 'delay_3', 'delay_4', 'delay_5'] | 3 ['press', 'tick', 'tick'] | delay_2=92.5%, delay_3=92.5%, delay_4=97.5%, delay_5=100.0% |
| counter_threshold | 5 | 5/7 | ['threshold_3', 'threshold_4', 'threshold_5', 'threshold_6', 'threshold_7'] | 3 ['inc', 'inc', 'inc'] | threshold_3=100.0%, threshold_4=95.0%, threshold_5=95.0%, threshold_6=95.0% |
| interacting_sequence | 5 | 3/4 | ['true_order', 'reverse_order', 'always_b'] | 1 ['b'] | always_b=65.0%, reverse_order=87.5%, true_order=100.0% |
| hidden_common_cause | 5 | 3/3 | ['common_cause', 'a_causes_b', 'b_causes_a'] | 1 ['set_a1'] | a_causes_b=80.0%, b_causes_a=80.0%, common_cause=100.0% |
| identical_observations_hidden_state | 3 | 3/3 | ['act_sets_1', 'act_sets_0', 'act_flips'] | 1 ['act'] | act_flips=72.5%, act_sets_0=50.0%, act_sets_1=90.0% |
| unseen_mechanism_combination | 6 | 12/18 | ['gate1_delay2_thr2', 'gate1_delay2_thr3', 'gate1_delay2_thr4', 'gate1_delay3_thr2', 'gate1_delay3_thr3', 'gat | 3 ['press', 'tick', 'tick'] | gate0_delay2_thr2=95.0%, gate0_delay2_thr3=95.0%, gate0_delay2_thr4=95.0%, gate0_delay3_thr2=95.0% |

Highlights:
- **Ambiguity is pervasive after limited observations:** 2/2 conditional hypotheses, 2/2 hidden-precondition, 4/6 delays, 5/7 thresholds, 3/4 sequence candidates, 3/3 common-cause hypotheses, 3/3 identical-observation candidates and 12/18 combined mechanisms fit training data exactly yet disagree on counterfactual interventions.
- **Identical observations with different hidden states:** both variants have identical initial visible observations (`x=0`) but `act` produces different visible outcomes; any deterministic visible-state program must be wrong on at least one hidden mode (`identical_observations_note` in `results/test_c_causal.json`). WorldCoder's world models are functions of observed state only — no belief state.
- **Counterfactual accuracy of dead-reckoned consistent hypotheses** ranges from 50–100% even among hypotheses that fit all training rows; e.g., `always_toggle` 75% vs conditional 100%; `a_causes_b`/`b_causes_a` 80% vs common cause 100%; hidden delay alternatives 92.5–100%; combined mechanisms all ~95% on the sampled counterfactuals while differing on targeted boundary interventions.
- **Observations to eliminate competing explanations (threshold example):** random exploration leaves 7 consistent thresholds after 1–2 observations and still 5 after 4; targeted repeated `inc` boundary probing reduces 7→1 in **3 observations**. WorldCoder's BM25 optimistic planner chases reward and does not guarantee targeted distinguishing tests (Test B); no explicit ambiguity-driven active experiment selection exists in upstream.

## 3. Genuine local-LLM causal discovery (concise bridge prompt, qwen2.5-coder:1.5b)

Each category variant-0 trained on its limited action subset (10-ish observations), one upstream synthesis call (2 LLM calls max), evaluated on 30 counterfactual intervention queries outside the observed history in the sandbox.

| Category | ok | Train exact | Transit ratio | Reward ratio | CF coverage % | CF accuracy % (accepted) | Correct/Emitted | Calls | Tokens |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| conditional_effect | True | False | 1.0 | 0.0 | 0.00 | N/A | 0/0 | 2 | 2781 |
| hidden_precondition | True | False | 1.0 | 0.75 | 70.00 | 66.67 | 14/21 | 2 | 2960 |
| delayed_consequence | True | True | 1.0 | 1.0 | 100.00 | 86.67 | 26/30 | 2 | 3244 |
| counter_threshold | True | True | 1.0 | 1.0 | 100.00 | 96.67 | 29/30 | 2 | 2841 |
| interacting_sequence | True | False | 0.5 | 0.0 | 66.67 | 40.00 | 8/20 | 2 | 2173 |
| hidden_common_cause | True | True | 1.0 | 1.0 | 26.67 | 50.00 | 4/8 | 2 | 3655 |
| identical_observations_hidden_state | True | True | 1.0 | 1.0 | 50.00 | 60.00 | 9/15 | 2 | 1777 |
| unseen_mechanism_combination | True | False | 1.0 | 0.8333333333333334 | 80.00 | 95.83 | 23/24 | 2 | 4159 |

- **Small familiar-style worlds can be synthesized by the local model:** counter-threshold reached exact training fit and **96.7%** c/f accuracy; delayed consequence exact training fit and **86.7%**; hidden precondition emitted 21/30 c/f predictions with 66.7% accuracy; interacting sequence and common cause were weaker; conditional_effect had perfect transit fit (`transit_success_ratio=1.0`) but reward function failed so c/f predictions all errored; identical-observations hidden-state reached 60.0% c/f accuracy (9/15 emitted); unseen-combination reached 95.8% (23/24 emitted) despite failing exact training fit; hidden common cause only emitted 8/30 with 50.0% accuracy; interacting sequence 40.0%.
- **No ambiguity recognition:** `WorldModel` returns a single `transit_code` + reward code; no confidence, no flag that multiple hypotheses fit the evidence, no belief over hidden states. Even when 2–12 hypotheses remain consistent, the output is one deterministic program. Ties in synthesis candidate selection are broken randomly (`synthesizer.py:743`), so a consistent-but-wrong hypothesis can be returned as if certain.
- **Missing rules / wrong causal assumptions:** LLM outputs hard-code observed patterns (e.g., thresholds/delays literal constants) and degrade on counterfactual sequences not in training; reward synthesis is a weak point (invented reward thresholds/done conditions; see Test F/J).

## 4. Verdict

- Causal rule discovery: **PARTIAL/FAIL** — small symbolic rule patterns can be guessed by LLM code synthesis under our concise bridge extension, but there is no systematic causal identification, no intervention-aware active experiment selection, no hidden-state belief, and no ambiguity reporting.
- Counterfactual accuracy target 95%: **FAIL** on independent counterfactual interventions; only the simplest threshold/delay cases approach target.
- Deterministic hypothesis elimination using targeted tests is feasible and cheap (3 observations in threshold example), confirming the earlier SafeDecisions finding that active distinguishing probes—not passive code generation—are what reduce ambiguity.
