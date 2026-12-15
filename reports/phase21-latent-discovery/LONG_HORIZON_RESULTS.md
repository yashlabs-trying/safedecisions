# Long-Horizon Strict Open-Loop Results

Evaluation schedule: one independent 1000-action sequence per environment from a fresh real world; model state is initialized from its own initial state (including inferred/represented latent initial values) and **never resynchronized** to reality. Reward is constant zero in this benchmark; comparisons cover acceptance, observed state, reward, terminated, invariants.

Horizons: 1, 10, 20, 40, 80, 100, 250, 1000.

## Budget 500 — trajectory completion and transition accuracy

| Config | Complete @1 | @10 | @20 | @40 | @80 | @100 | @250 | @1000 | Transition acc @1000 | Final state correct | Silent hallucination | Coverage | False-SAFE predictions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 31/36 | 14/36 | 6/36 | 6/36 | 6/36 | 6/36 | 6/36 | 6/36 | 54.7% | 50.0% | 36.5% | 86.1% | 7,477 (32.0% of accepted) |
| B | 33/36 | 14/36 | 6/36 | 6/36 | 6/36 | 6/36 | 6/36 | 6/36 | 58.2% | 52.8% | 35.8% | 90.7% | 7,846 (31.3%) |
| C | 27/36 | 6/36 | 5/36 | 5/36 | 5/36 | 5/36 | 5/36 | 5/36 | 46.7% | 41.7% | 26.8% | 63.9% | 6,164 (29.8%) |
| D | 35/36 | 24/36 | 24/36 | 23/36 | 23/36 | 23/36 | 22/36 | 17/36 | 78.6% | 77.8% | 14.1% | 91.6% | 3,485 (13.7%) |
| E | 35/36 | 26/36 | 26/36 | 25/36 | 25/36 | 24/36 | 23/36 | 18/36 | 81.3% | 80.6% | 12.9% | 93.4% | 3,158 (12.1%) |

Transition accuracy by horizon (matched/rows, no resync), budget 500:

| Config | @10 | @40 | @80 | @250 | @1000 |
|---|---:|---:|---:|---:|---:|
| A | 71.4% | 62.1% | 59.0% | 55.5% | 54.7% |
| B | 74.2% | 65.0% | 61.8% | 59.1% | 58.2% |
| C | 52.5% | 50.1% | 49.2% | 47.5% | 46.7% |
| D | 80.6% | 79.1% | 78.7% | 79.1% | 78.6% |
| E | **82.8%** | **81.9%** | **81.4%** | **81.5%** | **81.3%** |

## Budget 100 — long-horizon performance

| Config | Complete @10 | @40 | @80 | @100 | @1000 | Final state correct | Silent hallucination | Coverage | False-SAFE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 14/36 | 6/36 | 6/36 | 6/36 | 6/36 | 50.0% | 36.5% | 86.1% | 7,477 |
| B | 14/36 | 6/36 | 6/36 | 6/36 | 6/36 | 52.8% | 35.8% | 90.7% | 7,846 |
| C | 6/36 | 5/36 | 5/36 | 5/36 | 5/36 | 38.9% | 27.3% | 63.9% | 6,241 |
| D | 24/36 | 21/36 | 20/36 | 20/36 | 13/36 | 80.6% | 12.5% | 92.1% | 3,396 |
| E | 24/36 | 21/36 | 20/36 | 20/36 | 13/36 | 80.6% | 12.5% | 92.1% | 3,396 |

## Discovery versus 1000-step persistence

Genuine hidden discovery defined at 80 strict steps vs persistence to 1000 steps (all splits; denominator 27 deterministic hidden):

| Budget | D genuine@80 | D complete@1000 | E genuine@80 | E complete@1000 |
|---:|---:|---:|---:|---:|
| 20 | 3 | 1 | 3 | 1 |
| 50 | 10 | 6 | 10 | 6 |
| 100 | 15 | 9 | 15 | 9 |
| 250 | 17 | 10 | 16 | 10 |
| 500 | 18 | 12 | 20 | 13 |

- Every baseline/ C has 0 genuine latent discoveries; its 80/1000 completions are visible-state lookup/partial successes (mainly controls).
- D/E improve long-horizon completion dramatically (e.g., 1000-step complete 18/36 at E vs 6/36 A/B and 5/36 C at budget 500; 80-step complete 25/36 vs 6/36).
- **Solving hidden state on an 80-step evaluation does not guarantee 1000-step persistence.** Several D/E discoveries validated at 80 steps and fail by 1000 (e.g., `p21_mode_dev_gate` and `p21_mode_ho_four` selected a counter-like proxy that predicted 80 steps but diverged before 1000; `p21_delay_ho_burst`/`p21_mod_ho_accum5` fail 1000 although passing 80; see traces and raw records). Remaining failures are due to overfit observed rules / incomplete hypothesis validation, not execution-core drift.
- First-error horizon distribution and per-run first failures are in raw `open_loop.first_emitted_error`/`first_failure`; many non-discovered failures occur at step 1–20, whereas discovered models typically first error beyond 100 or never within 1000.
- Final-state correctness at 1000 improves from 50–53% (A/B) to 78–81% (D/E) at budget 500.

## Interpretation

Strict open-loop improvement follows genuine discovery but is amplified beyond the 80-step success count because partial latent models can still help on unseen sequences. However, a stricter discovery criterion requiring exact 1000-step persistence would reduce D/E successes to 12/27 (D) and 13/27 (E) at budget 500 (held-out 6/14, 7/14). Residual long-horizon failures remain an independent model-precision/validation problem after hidden state is proposed.
