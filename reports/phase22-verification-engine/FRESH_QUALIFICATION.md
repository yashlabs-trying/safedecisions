# Fresh Qualification

## Suite design and freeze

- 30 genuinely unseen environments in `phase22/fresh_worlds.py`, independent ground truth; 15 dev / 15 held-out; frozen with implementation commit `fa90bcf` before execution (manifest `phase22/fresh_manifest.json`, `evidence/fresh_manifest.json`).
- Categories: hidden counters4, hidden booleans4, interacting latent4, monotonic counters4, modular3, delayed3, rare exceptions2, deep distinguishing proxies2, ambiguous stochastic2, negative controls2. True hidden scope 26 (rare-visible included in denominator but cannot be genuine latent discovery; conservative).
- 1000-step strict open-loop evaluation from fresh world, no resync; budgets 20/50/100/250/500; 30×6×5=900 runs; elapsed 1,172 s (parallel with sealed; within 60-min post-freeze budget).

## Headline at budget 500 (hidden /26; construction /30)

| Config | Genuine80 | Strict1000 | Construction | Accuracy | Coverage | Hall. | False-SAFE | Ambiguous zero-FS | KeyErrors | Timeouts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 12 (46.2%) | 9 | 14 (46.7%) | 64.3% | 81.3% | 21.0% | 4,460 | 0/2 | 14 | 3 |
| B | **14 (53.8%)** | 12 | **16 (53.3%)** | **70.3%** | 80.6% | **12.87%** | 3,106 | 0/2 | 0 | 3 |
| C | 11 (42.3%) | 11 | 13 (43.3%) | 64.6% | 75.0% | 13.86% | 3,117 | 0/2 | 0 | 3 |
| D | 12 (46.2%) | **12** | 14 (46.7%) | 65.7% | 76.1% | 13.63% | 3,107 | 0/2 | 0 | 2 |
| E | 12 (46.2%) | **12** | 12 (40.0%) | 55.7% | 64.4% | 13.55% | 2,620 | 0/2 | 0 | 2 |
| F | 12 (46.2%) | **12** | 12 (40.0%) | 55.7% | 64.4% | 13.55% | 2,620 | 0/2 | 0 | 4 |

Held-out (15 envs; 13 hidden) at budget500: A gen6/13, succ6/15; B gen7/13, succ7/15; C/D/E/F gen4/13, succ4/15.

Budget curve hidden genuine /26: A 2/9/11/11/12; B 3/10/14/14/14; C 3/8/9/12/11; D 3/8/9/12/12; E/F 2/8/9/12/12 at 20/50/100/250/500.

## Category findings (B vs verification at budget500)

| Category | A | B | D | E/F | Notes |
|---|---:|---:|---:|---:|---|
| hidden boolean | 4/4 | 4/4 | 4/4 | 4/4 | fully solved |
| hidden counter | 1/4 | 1/4 | 1/4 | 1/4 | only capped/threshold case; nonzero-reset/other fail |
| interacting latent | 1/4 | **3/4** | 3/4 | 3/4 | B bug fix recovers two-flags/flag-count; mode+count/flag+delay fail |
| monotonic counters | 0/4 | 0/4 | 0/4 | 0/4 | trigger/effect synthesis failure remains; hall98.8% |
| modular | 1/3 | 1/3 | 1/3 | 1/3 | one case h1000 fixed by D/E verification (s1000 0→1) |
| delayed | 2/3 | 2/3 | 1/3 | 1/3 | E/F/verification reserve reduces discovery vs B; delay4 outside library |
| deep distinguishing | 2/2 | 2/2 | 2/2 | 2/2 | proxies solved consistently |
| rare exception | 1/2 | 1/2 | 0/2 | 0/2 | verification reserve/rollback hurts rare hidden; visible solved |
| ambiguous | 0/2 | 0/2 | 0/2 | 0/2 | zero false-safe 0/2; E/F uncertainty flagged but safe actions still wrong |
| negative controls | 1/2 | 1/2 | 1/2 | 0/2 | E/F over-abstain one observable control (`verification_unresolved`) |

## Conclusion

Fresh qualification **does not meet Phase22 targets**: best hidden discovery 53.8% vs70%, construction53.3% vs75%, strict1000 46.2% vs60%, silent hallucination12.87% vs<2%, coverage80.6% vs85. The frozen Phase22 verification layers improve known-regression long-horizon persistence but **do not generalize** to fresh unseen mechanisms; reserve of 20% budget and conservative uncertainty/refit hurt construction/modular/delayed/rare/controls. B (bug fix only) is the best fresh configuration; verification benefits are mechanism/regression-specific. Future verification must be adaptive/low-overhead and address monotonic-counter trigger, interacting composition, observed-effect synthesis, and stochastic abstention without over-abstaining controls.
