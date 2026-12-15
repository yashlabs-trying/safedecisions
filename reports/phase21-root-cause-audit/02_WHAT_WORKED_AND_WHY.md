# 02 — What Worked, Why, and Independent Ablations

## Verified ablation (identical 36 envs, seeds, budgets; 1,260 runs)

| Config | Genuine hidden80 (all 189 hidden-budget runs) | Genuine hidden budget500 /27 | Strict1000 budget500 /27 | Construction success budget500 /36 | Held-out acc budget500 | Coverage | Hallucination | False-SAFE | CPU total (252 runs) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A Phase17 | 0 | 0 | 0 | 6 | 54.7% | 86.1% | 36.5% | 7,477 | 39.8 s |
| B Phase20 falsification | 0 | 0 | 0 | 6 | 58.2% | 90.7% | 35.8% | 7,846 | 20.7 s |
| C B + incremental partial | 0 | 0 | 0 | 5 | 46.7% | 63.9% | 26.8% | 6,164 | 18.6 s |
| D C + latent generation | 63 | 18 | 12 | 23 | 78.6% | 91.6% | 14.1% | 3,485 | 57.9 s |
| E D + info-gain | **64** | **20** | **13** | **25** | **81.4%** | **93.4%** | **12.9%** | **3,158** | 73.7 s |

Independent contribution: **latent-state generation (C→D) is by far the largest effect** (+63 hidden discoveries, +18 construction successes at budget500, ~15 pp accuracy, ~16 pp hallucination reduction). Incremental construction alone (B→C) **hurts** coverage/accuracy and does not discover hidden state. Aggressive falsification (A→B) gives small accuracy/coverage gains but no hidden construction. Information-gain (D→E) is small/inconsistent: +2 genuine budget500 overall, +1 held-out, +1 construction success, lower false-SAFE, but slightly worse at 250 and ~27% more CPU overall; up to budget100 D/E are identical because the surviving candidate pool usually has one hypothesis by validation time. E is not simply "more intelligent"; its gains come with more computation and only when multiple candidates remain to discriminate (and can still mis-select proxies).

## Why Phase21 worked

- **Detection was converted into a representation search.** Same-context contradictions generated a finite candidate set of compact latent dynamics; candidate consistency plus bounded observed-rule fitting produced executable latent models. This is the mechanism absent in A/B/C.
- **De Bruijn order-4 exploration generated all 4-action patterns for ≤3 actions** without restarting, supplying rich short histories and exposing latent state to candidate replay.
- **Explicit latent update expressions** (toggle, counter, cap, mod cycle, timer, previous-action flag, flag+counter) let the engine represent hidden dynamics directly rather than trying to fit a visible-state Markov model.
- **Fresh-sequence validation** filtered enough candidates to produce real 80-step discoveries; at budget500 E found 20/27 deterministic hidden cases.
- **No unnecessary latent invention:** 0/42 negative-control runs introduced latent variables; straightforward observable rules did not trigger need-state/latent search.

## Cases where Phase21's representation was truly predictive vs proxy

Of 20 E budget-500 genuine80 discoveries:

- **Behaviorally equivalent or correct predictive representations:** inverted-boolean equivalents `flag_dev_latch` and `flag_ho_guard`; same-family flags/counters/modes; delayed timers; previous-action flags; modular cycles; flag+counter interactions. Several are genuinely learned mechanisms (not just parameters of a one-off lookup) and complete 1000-step unseen schedules.
- **Pass-80/fail-1000 (7):** `flag_dev_gate` (latent dynamics correct; observed press precondition missing `v0<5` cap), `prev_ho_pair` (latent previous-action correct; value effect tree overfit), `mode_dev_gate` & `mode_ho_four` (wrong counter proxy), `delay_dev_double`/`delay_ho_burst` (timer correct, value effect overfit), `mod_ho_accum5` (counter proxy).
- **Passes 1000-step schedule but not truly equivalent:** `mod_ho_gate4` selected an unbounded counter proxy with learned precondition `h==2||h==6`; shortest distinguishing sequence is 11 actions (`advance×10, unlock`), longer than the evaluation schedule's first opportunity/observed failure. This shows the held-out 1000-step completion judge can still be fooled by action-order aliasing; stricter equivalence checking is needed.
- **Mechanisms with largest improvement:** latent flags/delays/modular/previous-action eliminated the largest hallucination and long-horizon failure blocks; controls/familiar mechanisms show no latent invention.

## What did not work in Phase21

- Incremental partial construction alone (C) lowered coverage to 63.9% and gave zero hidden discoveries.
- **Validation:** short generic probes (max length 4) certified wrong proxies; all wrong-proxy shortest counterexamples are 6–8 actions. Oracle correct candidate insertion (Experiment C) does not fix boundary overfit.
- **Trigger:** monotonic hidden counters (`cnt_bonus`, `cnt_phase`) never revisit the same visible state/action along the continuous exploration path; `need_state` is never recognized (0/500).
- **Observable-rule synthesis:** `cnt_bonus`, `cnt_phase`, `mode_router` fail even with full latent state exposed (Experiment A: 24/27 strict80, 19/27 strict1000) and with oracle hypothesis supplied (Experiment B same); deeper effect grammar fixes only `mode_router` (Experiment E: 25/27, 20/27).
- **Stochastic/ambiguity and certificates:** 0/21 correct whole-model refusals and 2,137 false-SAFE on ambiguous runs; certificates are self-attested and content-unbound.
- **Implementation:** 24 KeyErrors and 10 timeouts; diagnostic fix + 8 s cap raises E/D genuine80 from 20/18 to 22/27 and 1000-step from 13/12 to 15/27 (still 2 timeouts).
