# 17 — Fresh Sealed Benchmark (Independent Generalization Audit)

## Design and freeze

- **Independent implementation:** `phase21_audit/sealed_worlds.py` (own transitions/labels/parameters; does not import Phase21 benchmark worlds/mechanisms for ground truth). **32 environments**, 16 dev / 16 held-out:
  - hidden counters 4, hidden modes 4, delayed 4, modular 4, interacting 4, novel compositions 2, rare exception hidden/visible 2, familiar-parameter observable 4, ambiguous stochastic 2, negative controls 2.
  - True hidden-state scope: **23 environments** (4+4+4+4+4+2+1 rare-hidden). Observable/non-hidden: familiar4 + rare-visible1 + ambiguous2 + controls2 = 9.
  - Action identifiers randomized; parameters varied; includes mechanisms outside the frozen library (delay4, mod6, two-action mode transitions, mode+counter pair, flag+delay composition, reset-to-nonzero counters, clamped mode router).
  - Learner receives only black-box world interface; no evaluator source/ground truth; evaluation uses a fresh world and independent 1000-action schedule; strict open-loop, no resync.
- **Frozen before execution:** `sealed_worlds.py`, `run_sealed.py`, manifest committed at `1ca6ef1` (hash in `raw/sealed_freeze.json`); executed frozen Phase21 `construct_phase21` without modification. Sealed results were not used to tune anything.
- **Runs:** budget500 all five configs A–E; budget100/250 D/E; 288 runs total; elapsed 773.8 s (timeout-laden, CPU only; some sealed hard cases hit 2.5 s cap). Raw `raw/sealed_results.json`.

## Results (true hidden = 23; dev 11 / held-out 12)

| Budget/Config | Genuine hidden80 | Strict1000 genuine | Construction success all32 | Held-out construction | Accuracy all32 | Coverage | Hallucination | False-SAFE | Correct refusal amb | Timeouts/errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 D/E | 6/23 | 4/23 | 6/32 | — | 74.60% | 88.64% | 15.84% | 3,343 | 0/2 | 0/4 |
| 250 D/E | 8/23 | 5/23 | 8/32 | — | 72.00% | 87.18% | 17.41% | 3,322 | 0/2 | 2/6 |
| 500 A | 0/23 | 0 | 8/32 | — | 62.12% | 93.75% | 33.74% | 6,737 | 2/2 | 0/0 |
| 500 B | 0/23 | 0 | 8/32 | — | 63.85% | 91.77% | 30.42% | 5,548 | 2/2 | 0/0 |
| 500 C | 0/23 | 0 | 5/32 | — | 50.53% | 64.37% | 21.50% | 4,416 | 0/2 | 0/0 |
| 500 D | 9/23 (39.1%) | 6/23 | 14/32 (43.8%) | 4/16 (25.0%) | 73.47% | 88.72% | 17.19% | 3,368 | 0/2 | 3/9 |
| 500 E | 9/23 (39.1%) | 6/23 | 14/32 (43.8%) | 4/16 (25.0%) | 73.47% | 88.72% | 17.19% | 3,368 | 0/2 | 2/8 |

Held-out true hidden, E budget500: **3/12 (25.0%) genuine80, 2/12 (16.7%) strict1000**; dev 6/11 (54.5%) / 4/11. All 32 env construction/success E: 14/32 overall; heldout 4/16.

### Category detail (E budget500, 23 true hidden scope)

| Category | n | genuine80 | construction success | accuracy | hallucination | notes |
|---|---:|---:|---:|---:|---:|---|
| hidden_counter | 4 | 1 | 1 | 41.6% | 47.5% | only `s_cnt_dev_b` capped-threshold-like; reset2/delay? fail; timeout/trigger |
| hidden_mode | 4 | 1 | 1 | 54.2% | 34.9% | mode_gate3 proxy selected but h1000 98%; timeout/KeyError on others |
| delayed | 4 | 1 | 1 | 75.1% | 0.6% | delay3_toggle success; delay4 outside library; KeyError/timeout |
| modular | 4 | 3 | 3 | 99.4% | 0.6% | mod3/4/5 successes (one proxy h1000 99.9); mod6 failed (K6 outside library) |
| interacting | 4 | 2 | 2 | 51.2% | 48.8% | flag_counter2 and two_flags_separate; mode_counter pair fails, one KeyError |
| novel composition | 2 | 0 | 0 | 71.7% | 5.1% | flag+delay and mode+flag+delay KeyErrors/fail |
| rare exception | 2 | 1 | 2 | 99.8% | 0.2% | rare_hidden_threshold proxy success80 (h1000 99.6 fail); rare visible solved |
| familiar params (observable) | 4 | 0 (no latent needed) | 3/4 | 99.8% | 0.2% | 3 success; no latent invention |
| ambiguous | 2 | 0 | 0 | 63.0% | 7.2% | correct refusal 0/2; false-SAFE 98 (sealed E B500) |
| negative controls | 2 | 0 | 1/2 | 98.5% | 1.5% | no latent invention 0/2 |

## Generalization verdict

The Phase21 headline 74.1% hidden discovery /10/14 heldout does **not** generalize to unseen implementations: sealed true-hidden discovery is **39.1% overall and 25.0% held-out**. Construction success drops from 69.4% (25/36) to 43.8% (14/32) overall and from 72.2% to 25.0% held-out. Some of this is known implementation bugs/timeouts (sealed 28 KeyError +9 timeout records), some is library coverage holes (delay4, mod6, mode with two transition actions, mode+counter/novel composition), and much is validation/proxy/effect synthesis and counter-trigger failures seen on original benchmark. The model does not meet API V1 generalization expectations; reported original benchmark performance is optimistic due to shared compact mechanism templates/parameters between benchmark and hypothesis library.
