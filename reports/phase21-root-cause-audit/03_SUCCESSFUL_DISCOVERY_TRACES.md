# 03 — Successful Discovery Traces (Configuration E, Budget 500)

All 20 genuine deterministic hidden discoveries from `reports/phase21-latent-discovery/raw/phase21_results.json`. "True kind" is the ground-truth benchmark mechanism; "selected" is the automatically chosen latent hypothesis. Full learned rules and per-run evaluation are in raw records and `traces/`; `raw/all_success_proxy_classification.json` contains shortest distinguishing sequence analysis for every success.

| Env | Split | True mechanism | Hidden init | Selected hypothesis | Latent | First contradiction | Need state | First consistent | First validated | Hyp checks | Targeted exp. | Revisions | Strict80 acc | Strict1000 | Class |
|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| p21_flag_dev_gate | dev | flag_gate_toggle_reset | F | bool_toggle_reset(toggle=pulse,reset=reset,init=F) | 1 | 6 | 6 | 45 | 60 | 408 | 5 | 6 | 100% | 99.0% (fail) | correct latent, boundary-rule overfit |
| p21_flag_dev_latch | dev | flag_latch_set_reset | F | prev_action_flag(trigger=set_off,init=T) | 1 | 6 | 6 | 45 | 53 | 412 | 3 | 6 | 100% | 100% | behaviorally equivalent inverted flag |
| p21_flag_ho_guard | holdout | flag_guard_toggle | T | bool_toggle(flip,init=F) | 1 | 2 | 10 | 45 | 167 | 818 | 6 | 9 | 100% | 100% | behaviorally equivalent inverted flag |
| p21_flag_ho_sync | holdout | flag_mirror_toggle | F | bool_toggle(flip,init=F) | 1 | 12 | 12 | 45 | 53 | 408 | 3 | 7 | 100% | 100% | correct mechanism |
| p21_cnt_dev_cap | dev | counter_cap_bonus | 0 | counter_inc_reset(inc=push,reset=fire,init=0) | 1 | 8 | 13 | 45 | 58 | 140 | 6 | 6 | 100% | 100% | behaviorally equivalent (cap irrelevant for threshold) |
| p21_prev_dev_repeat | dev | prev_repeat_boost | F | prev_action_flag(trigger=tap,init=F) | 1 | 13 | 21 | 45 | 351 | 2043 | 20 | 20 | 100% | 100% | correct mechanism; expensive (20 exp/20 rev) |
| p21_prev_dev_strike | dev | prev_strike_gate | F | prev_action_flag(trigger=arm,init=F) | 1 | 13 | 16 | 45 | 52 | 409 | 4 | 7 | 100% | 100% | correct mechanism |
| p21_prev_ho_pair | holdout | prev_pair_effect | F | prev_action_flag(trigger=prime,init=F) | 1 | 13 | 21 | 45 | 200 | 1229 | 14 | 16 | 100% | 96.3% (fail) | correct latent, value-effect overfit |
| p21_prev_ho_sequence | holdout | prev_sequence_gate | F | prev_action_flag(trigger=key,init=F) | 1 | 13 | 16 | 45 | 52 | 409 | 4 | 7 | 100% | 100% | correct mechanism |
| p21_mode_dev_gate | dev | mode_gate (K=3) | 0 | counter_inc_reset(inc=turn,reset=reset,init=0) | 1 | 12 | 12 | 45 | 396 | 1226 | 11 | 10 | 100% | 99.9% (fail) | wrong proxy family |
| p21_mode_ho_four | holdout | mode_four (K=4) | 0 | counter_inc_reset(inc=cycle,reset=reset,init=0) | 1 | 12 | 12 | 45 | 111 | 822 | 8 | 9 | 100% | 99.4% (fail) | wrong proxy family |
| p21_delay_dev_signal | dev | delay_signal (D=2) | (F,0) | delay_timer(start=send,tick=tick,clear=clear,D=2) | 2 | 2 | 2 | 45 | 54 | 408 | 3 | 8 | 100% | 100% | correct mechanism |
| p21_delay_dev_double | dev | delay_value (D=3) | (F,0) | delay_timer(D=3,start=arm,tick=wait,clear=cancel) | 2 | 2 | 2 | 45 | 54 | 408 | 3 | 7 | 100% | 99.4% (fail) | correct timer, value-effect overfit |
| p21_delay_ho_toggle | holdout | delay_toggle (D=2) | (F,0) | delay_timer(D=2,start=start,tick=tick,clear=drain) | 2 | 2 | 2 | 45 | 54 | 408 | 3 | 8 | 100% | 100% | correct mechanism |
| p21_delay_ho_burst | holdout | delay_value (D=3) | (F,0) | delay_timer(D=3,start=charge,tick=tick,clear=reset) | 2 | 2 | 2 | 45 | 54 | 408 | 3 | 7 | 100% | 99.5% (fail) | correct timer, value-effect overfit |
| p21_mod_dev_gate3 | dev | mod_gate (K=3) | 0 | mode_cycle(step,mod=3,reset=reset,init=0) | 1 | 21 | 21 | 45 | 442 | 1231 | 12 | 11 | 100% | 100% | correct mechanism (expensive) |
| p21_mod_ho_gate4 | holdout | mod_gate (K=4) | 0 | counter_inc_reset(inc=advance,reset=reset,init=0) | 1 | 12 | 12 | 45 | 300 | 1229 | 9 | 11 | 100% | 100% | proxy; shortest distinguishing sequence length 11 |
| p21_mod_ho_accum5 | holdout | mod_accum (K=5) | 0 | counter_inc_reset(inc=tick,reset=reset,init=0) | 1 | 6 | 6 | 45 | 381 | 2042 | 19 | 15 | 100% | 98.3% (fail) | wrong proxy family |
| p21_inter_dev_flagcnt | dev | flag_counter_combo | (F,0) | flag_counter(toggle=pulse,inc=work,reset=score) | 2 | 12 | 12 | 45 | 81 | 825 | 9 | 8 | 100% | 100% | correct mechanism |
| p21_inter_ho_flagcnt3 | holdout | flag_counter_combo | (F,0) | flag_counter(toggle=flip,inc=produce,reset=cash,init=(F,0)) | 2 | 12 | 12 | 45 | 86 | 825 | 10 | 8 | 100% | 100% | correct mechanism |

## Representative progression trace (new boolean flag gate, E budget 500)

1. Initial observation `x=0`, actions randomized. Initial visible rules from first 4 actions.
2. De Bruijn stream reaches action 4; first contradiction/prediction error at action 6; same-context conflict at action 6 -> need_state recognized.
3. Warm-up reaches action 45; 408 hypotheses generated; 380 inconsistent/fit-failed rejected quickly; 4 simplest consistent fitted (candidate pool).
4. Targeted experiments around actions 46–59 distinguish candidates; candidate `bool_toggle_reset(init=False)` survives; fresh validation predictions exact on 3 short sequences; adopted at action 60; model revision count 6.
5. Exploration continues to 500 actions; no other mechanism required. Final model predicts strict 80-step heldout perfectly; 1000-step fails at the 7-action `pulse + 6×press` boundary (missing threshold v0<5), showing validation/experiment horizon gap.
6. False-SAFE during heldout: 10 accepted predictions, all after boundary state; not caught by discovery.

## Comparative mechanism observations

- **Successful genuine predictive mechanisms:** flag toggle/reset, previous-action gating, delay timers, modular mode cycles, flag+counter interactions; all pass independent 1000-step schedules when learned rules cover the state ranges exercised.
- **Parameters of a predefined mechanism vs genuine state:** all successes select a hypothesis family/parameters from the generic library and then fit observed rules; with a finite library, "discovery" partly means identifying family parameters plus initial values. Where an alternate family is behaviorally equivalent (`flag_dev_latch`, `flag_ho_guard`, `cnt_dev_cap`, possibly `mod_ho_gate4` on tested horizon), the result is behaviorally valid; where it is a wrong proxy, long-horizon failure or a longer distinguishing sequence exposes it.
- **Unnecessary complexity:** none on negative controls (0/42 latent inventions); some successes use 2 latent variables only when required (delays, flag+counter); `prev_dev_repeat`/`mod_ho_accum5` show high cost (20 exp/19–20 revisions, 2,043 hypotheses) for single mechanisms, indicating validation inefficiency.
- **Largest improvements:** delayed and flag mechanisms jump to correct long-horizon models with small latency; mode/counter boundary and proxy issues dominate residual long-horizon errors.
