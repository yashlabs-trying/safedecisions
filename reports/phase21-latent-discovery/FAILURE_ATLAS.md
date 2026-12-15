# Failure Atlas

Each run has an `earliest_failure` diagnosis bucket derived from its attempt record and 1000-step held-out evaluation; raw per-run fields: `earliest_failure`, `metrics.failure_stage`, `hypothesis_outcomes`, `learned_rule_summary`, `open_loop.first_failure`, `error`. Selected traces are in `traces/`; every hypothesis attempt/outcome is in `raw/hypothesis_attempts.jsonl.gz`.

## Earliest-failure distribution (30 hidden envs, includes 3 ambiguous; per budget)

| Budget | Config | Success | Failed to detect contradiction | Failed to recognize missing state | No hypotheses generated | No consistent hypothesis in representation | Competing hypotheses behaviorally equivalent on probes | Validated but held-out fidelity failed | Validation failed / no fresh sequence | Rollback | Computational timeout | No latent generation (C) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | D/E | 3 | 1 | 6 | 1 | 0 | 5 | 8 | 3 | 0 | 0 | 0 |
| 50 | D/E | 10 | 0 | 2 | 0 | 0 | 5 | 6 | 2 | 2 | 0 | 0 |
| 100 | D/E | 15 | 0 | 2 | 0 | 0 | 3 | 6 | 0 | 0 | 0 | 0 |
| 250 | D | 17 | 0 | 2 | 0 | 0 | 1 | 4 | 0 | 0 | 2 | 0 |
| 250 | E | 16 | 0 | 2 | 0 | 0 | 1 | 4 | 0 | 0 | 3 | 0 |
| 500 | D | 18 | 0 | 2 | 0 | 0 | 1 | 1 | 0 | 0 | 4 | 0 |
| 500 | E | 20 | 0 | 2 | 0 | 0 | 1 | 1 | 0 | 1 | 1 | 0 |

C has 27/27 `representation_unavailable_no_latent_generation`; A/B mark all 27 as baseline architecture without latent discovery (plus 3 ambiguous environment failures). D/E rows omit a separate `incomplete_discovery` column (1 run at 250/500) and the 3 ambiguous rows per budget (`environment_fundamentally_unidentifiable_or_stochastic`); adding them totals 30 hidden runs.

## Failure modes by mechanism family (budget 500)

| Mechanism | D result | E result | Dominant earliest causes |
|---|---|---|---|
| Hidden boolean flags | 4/4 discovered | 4/4 | none at 500 (some need >20 actions: gate/latch discover at 50) |
| Hidden counters | 1/4 | 1/4 | `failed_to_recognize_missing_state` (bonus, phase), timeouts (balance) at 500; cap discovered early |
| Previous-action dependencies | 2/4 | **4/4** | D timeouts on repeat/pair; E succeeds at 500 but some fail 1000-step persistence |
| Internal modes | 2/4 | 2/4 | wrong simpler `counter_inc_reset` hypothesis validated on fresh suite but fails held-out 1000; router timeout; gate selected proxy but h1000 false |
| Delayed effects | 4/4 | 4/4 | none at 500; some fail strict 1000 persistence while passing 80 |
| Modular counters | 3/3 | 3/3 | none at 500; `mod_ho_accum5` selected proxy fails h1000 |
| Interacting hidden variables | 2/4 | 2/4 | stale-node KeyError on `two_flags` cases; flag_counter successes |
| Ambiguous/stochastic | 0/3 | 0/3 | correct non-discovery; but correct whole-model refusal 0/3 (partial predictions emitted) |
| Negative controls | no latent invention | no latent invention | D/E controls success 5/6 at high budgets vs A/B 6/6; incremental partial model slightly weaker |

## Representative failure traces

1. **`traces/flag_latch_wrong_hypothesis.json`** — `p21_flag_dev_latch`, D, budget 100. Correct hypothesis is `bool_set_reset(set_on, set_off)`; engine fitted a simpler `prev_action_flag` and validated it on fresh sequences from the generic cache, but it predicts held-out accuracy 0.8% and hallucination 99.2%. `validated_latent_discovery = true` but `genuine_hidden_discovery = false`; earliest failure `validated_hypothesis_failed_heldout_fidelity`. Root cause: independent validation sequences were insufficiently discriminating; no requirement that the validated hypothesis be the unique behaviorally non-equivalent candidate or pass a broader adversarial suite.
2. **`traces/mode_gate_wrong_hypothesis.json`** — `p21_mode_dev_gate`, D, budget 100. Selected a `counter_inc_reset` proxy instead of the hidden 3-mode cycle; held-out accuracy 92.5% / h80 ~93.75 but 1000-step complete false. Wrong representative can fit the validation sequences while diverging later.
3. **`traces/ambiguous_randomgate.json`** — stochastic environment: no consistent deterministic latent hypothesis; D/E still emit partial visible-model predictions and false-SAFE outcomes rather than whole-model UNKNOWN. Correct-refusal logic is missing.
4. **`traces/balance_timeout.json`** — `p21_cnt_ho_balance`, D, budget 250: per-run 2.5 s computational timeout at 47 actions during candidate evaluation/model fitting; censored failure `computational_budget_exhausted`. Similar timeouts occurred at 250/500 on remove/repeat/pair/mode cases (10 timeouts total across A–E; 6 D, 4 E).
5. **`traces/interacting_keyerror.json`** — `p21_inter_dev_flags`, D, budget 100: `KeyError: 49` in deferred-consistent candidate handling. A stale latent-node map was reused after new node IDs were created; this affected 24 runs (modes, modular, interacting flags) and is a concrete implementation defect, not a conceptual limit.
6. **`traces/prev_pair_D_timeout.json` vs `traces/prev_pair_info_guided_E.json`** — `p21_prev_ho_pair` at budget 500: D times out (only 53.75% h80) while E reaches a genuine discovery at 200 actions (h80 complete; h1000 false). Shows both the benefit of information-guided tests on hard cases and their high action cost.

## Unsuccessful-discovery taxonomy (earliest point of failure)

- **Fail to detect contradiction:** only at budget 20 (1 run); later budgets detect contradictions for all deterministic hidden cases because De Bruijn order-4 exploration exercises varied 4-action histories.
- **Detect contradiction but never recognize missing state:** 6 at budget 20, 2 at 50–500 (e.g., hidden counter bonus/phase where visible changes are monotonic and no exact same visible state-action conflict is found quickly; model may fit visible proxies).
- **Recognize missing state but generate no useful consistent hypothesis / representation unavailable:** zero after budget 20 in D/E; the compact library covers boolean flags, counters (unbounded/capped/up-down), modes/modular cycles, delayed timers, previous-action flags, and two interacting flags/flag+counter. Remaining failures after early budgets are validation/selection/compute, not missing template families—except counters whose hidden state interacts with visible thresholds without same-context conflict (`failed_to_recognize_missing_state`).
- **Hypotheses indistinguishable or overfit validation:** `competing_hypotheses_behaviorally_equivalent_on_probes` (5 at 20/50, 3 at100, 1 at250/500) and `validated_hypothesis_failed_heldout_fidelity` (8 at20, 6 at50, 6 at100, 4 at250, 1 at500 D /1 E). These are the dominant post-budget-50 failure; validation on a few fresh generic sequences is too weak to guarantee held-out fidelity and uniqueness.
- **Computational budget exhausted:** 6 D /4 E timeouts at 250/500 (worst on balance counter, previous-action repeat/pair, mode router); 2.5s wall cap.
- **Implementation exceptions:** 24 KeyError runs (12 D +12 E) from stale latent maps when deferred candidates were fitted after new nodes; 10 timeout errors total (34 error records overall).
- **Fundamentally unidentifiable/stochastic:** 3 ambiguous environments never discovered (expected); but D/E correct refusal = 0/3 per budget (partial predictions emitted), a separate safety gap.
- **Incorrect initial hidden state / update rule synthesis:** not the dominant earliest failure after budget 50; the hypothesis library explicitly represents initial values and updates, and fast precondition/effect synthesis fits successful categories.
- **Composition failure:** interacting hidden variables are only 2/4 discovered at 500; two cases hit the KeyError bug and/or competing/equivalent proxy selection. This remains a real composition/validation weakness.

## Earliest bottleneck across the experiment

The single biggest remaining algorithmic bottleneck is **hypothesis validation and selection under finite experiments**: D/E can generate the correct compact latent family and often fit observations, but cannot reliably distinguish the correct mechanism from simpler behaviorally-overfit proxies (latch, mode gate/mode four, delay burst, modular accum) using a few fresh sequences; wrong hypotheses are periodically “validated” and only exposed at 1000-step held-out evaluation. Secondary bottlenecks are missing same-context conflict detection for some counter mechanisms and computational cost of expensive candidate fitting (timeouts).
