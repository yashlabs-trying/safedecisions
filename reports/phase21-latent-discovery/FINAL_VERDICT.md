# Final Verdict

## Executive answers (direct)

1. **Can incremental construction discover hidden states?**
   **Yes, partially, for deterministic compact hidden mechanisms — and only with contradiction-driven latent generation (D/E).** At budget 500 E achieves genuine hidden-state discovery on **20/27 (74.1%)** deterministic hidden environments overall and **10/14 (71.4%)** fresh held-out environments under the 80-step strict-open-loop criterion. Under the stricter 1000-step persistence criterion it drops to **13/27 (48.1%)** overall and **7/14 (50.0%)** held-out. D reaches 18/27 and 9/14 (80-step), 12/27 and 6/14 (1000-step). A/B/C achieve **0** genuine hidden discoveries; they can detect contradictions or partially gate actions but do not construct hidden state. No false latent variable is invented on any of the 42 negative-control runs.

2. **How many hypothesis attempts does successful discovery require?**
   Successful runs generate/check a median of **409** hypotheses at budget 20–250 and **410** (D) / **615** (E) at budget 500, with minimum **140** and maximum **2,042**. These include cheap logical-consistency checks and precondition rejects; an incorrect-hypothesis elimination median is **120 at budget 20, 348 at 50, 397 at 100, 406 at 250, 407 (D)/570 (E) at 500**. Only the simplest few consistent candidates are model-fitted (median 27.5 D / 31.5 E candidate model constructions per budget-500 success).

3. **How many targeted experiments are required?**
   Median **3** at budget 20, **4** at 50/100, **4–5** at 250, **6** at 500; p90 up to **15** at 500. Each is a real 2–4-action sequence chosen to distinguish hypotheses or validate a survivor.

4. **How many real actions are required?**
   No genuine discovery at budget 5 or 10. Successful independent validation occurs at median **18 actions at budget 20**, **37.5–38 at 50**, **54 at 100**, **56–58 at 250**, **59 (D)/70 (E) at 500**; minimum **18**; p90 at budget 500 is **386 (D)/382 (E)**, max442. Unsuccessful runs are censored at the budget limit and remain in denominators.

5. **How many model revisions are required?**
   Working-model revisions before validation: median **6 at budget 20**, **7 at 50/100/250**, **8 at budget 500**; p90 7–15. Rollbacks after provisional adoption are rare among successful runs (median 0, p90 1).

6. **Which hidden mechanisms are easiest to discover?**
   **Delayed effects** (4/4 at budget 100), **hidden boolean flags** (4/4 at budget 50), **hidden capped counter** (discovered from budget 20), **previous-action flags** (E 4/4, D 2/4 at 500), **modular counters** (3/3 at 500), and **flag+counter interacting** cases (2/4 at 100–500). At budget 500 E discovers 100% of flags, delay, modular and previous-action (E) cases.

7. **Which mechanisms remain impossible for the current architecture?**
   - **Fundamentally ambiguous/stochastic environments:** 0/3 discovered (expected), and D/E also produce **0/3 correct whole-model refusals per budget** (0/21 overall) while emitting partial/false-SAFE predictions (2,137 false-SAFE across 21 ambiguous runs). A deterministic latent engine cannot predict aleatoric randomness, but it must expose UNKNOWN.
   - **Some hidden counters (3/4 still fail at budget 500):** `counter_bonus`, `counter_phase` fail to recognize same-context missing state; `counter_balance` exhausts the 2.5 s compute cap.
   - **Some internal modes (2/4 fail at 500):** a simpler counter proxy is fitted and accepted by limited validation but fails held-out/1000-step behavior.
   - **Two interacting-variable cases (2/4 fail at 500):** stale-node KeyError bug (two-flags benchmarks) and equivalent-proxy selection.
   These are algorithmic/validation/implementation limits, not representations impossible in principle.

8. **Does active experimentation outperform random experimentation?**
   Active targeted experimentation (D/E) massively outperforms the random-validation baselines A/B: genuine discoveries 63–64 vs 0; accuracy 60.2–60.4% vs 50.6–54.3%; silent hallucination 30.1% vs 41.5–45.0%. **No separate pure-random targeted-experiment configuration was run.** Among active strategies, information-guided E is only modestly and inconsistently better than sequential targeted D: at budget 500 E has 20 vs 18 genuine discoveries (held-out 10 vs 9) and lower false-SAFE (3,158 vs 3,485), but at 250 D has 17 vs 16, and E costs more CPU/timeouts. Both are valid active variants; information gain is not the dominant source of the gain over baselines.

9. **Does incremental construction reduce incorrect assumptions?**
   C's incremental partial model alone does not discover hidden state and substantially lowers coverage/accuracy. D/E reduce silent hallucination from 45.0% (A) to 30.1–30.2% across all budgets and from 36.5% to 12.9–14.1% at budget 500, and reduce false-SAFE by ~29% overall / ~55% at budget 500. However, **27 D and 27 E runs (all budgets) claimed a validated latent model that failed held-out fidelity**, so incorrect assumptions are reduced but not eliminated; validation/selection remains a weakness. Controls show no unnecessary latent-variable invention.

10. **Does latent-state discovery improve unfamiliar environment construction?**
    **Yes.** Construction success across all budgets rises from 26/252 (A), 29/252 (B), 24/252 (C) to **87/252 (D)** and **88/252 (E)**. At budget 500: A/B/C 6/6/5 of 36 vs D 23/36 and E 25/36; held-out 3/3/3 of 18 vs D 12/18 and E 13/18. Most of the gain is on hidden environments; controls are comparable/slightly lower for D/E (5/6 at high budgets).

11. **Does it improve strict 80-step simulation?**
    **Yes.** At budget 500 strict 80-step complete is 6/36 A, 6/36 B, 5/36 C vs **23/36 D and 25/36 E**; 80-step transition accuracy is 81.4% E vs 59.0–61.8% A/B. At budget 100, 20/36 for D/E vs 5–6/36 baselines. It also improves longer horizons: 1000-step complete at budget 500 is 18/36 E (17 D) vs 6/36 A/B and 5/36 C; final-state correctness 80.6% vs 50.0–52.8%.

12. **Does it reduce silent hallucinations at meaningful coverage?**
    **Yes at budget 500 and in aggregate.** E: 93.4% useful coverage with 12.9% silent hallucination and false-SAFE 12.1% of accepted predictions vs A: 86.1% coverage, 36.5% hallucination, 32.0% false-SAFE. Across all budgets E: 86.4% coverage/30.1% hallucination vs A 92.1%/45.0% (some coverage cost). This is not blanket refusal (all budgets include construction successes and high emitted coverage; controls emit ~95–100%). Caveat: stochastic/ambiguous environments still see partial false-SAFE predictions (2,137 across 21 D/E ambiguous runs).

13. **What is the computational cost?**
    Full benchmark (36 envs × 5 configs × 7 budgets = 1,260 runs) took **211.5 s sequential wall time** (under the 45-minute target), CPU only/no GPU/no LLM/no paid API. Total CPU: A 39.8 s, B 20.7 s, C 18.6 s, D 57.9 s, E 73.7 s. Peak process RSS ≈**56 MB**. 10 runs timed out at 2.5 s, and 24 runs had a deferred-candidate KeyError bug (34 error records total). E is the most expensive (info-gain experimentation + fewer timeouts at high budgets).

14. **What is the single biggest remaining algorithmic bottleneck?**
    **Hypothesis validation and selection under finite real experiments.** The compact latent library and contradiction-driven expansion can generate adequate candidate mechanisms for most deterministic families, but a simpler wrong proxy can fit all collected evidence and a few fresh validation sequences, be declared valid, and later fail held-out or 1000-step evaluation (e.g., latch, mode gate/four, delay burst, modular accum). The next narrow research problem is **identifiability-aware hypothesis discrimination and model-version selection** — choosing experiments and a validation certificate that distinguish competing behavioral hypotheses, require uniqueness/equivalence classes, and preserve a previous model unless the new one wins on independent evidence — followed by fixing the deferred-candidate latent-map KeyError and adding explicit stochastic/UNKNOWN gates.

## Adoption verdict

- **Adopt D/E as the Phase21 experimental architecture, with E preferred only conditionally.** Incremental construction plus contradiction-driven latent state generation is the first configuration that converts detection into genuine hidden-state construction at scale in this program. E has a small edge at budget 500 (20 vs 18 genuine; 10 vs 9 held-out; lower false-SAFE) at higher CPU; D is simpler/cheaper and better at 250.
- **Do not production-deploy D/E yet.** Required before production: (a) stronger validation/identifiability certificate and model-version tournament; (b) fix deferred-candidate stale latent-map KeyError (24 failed runs); (c) explicit whole-model UNKNOWN for stochastic/unidentifiable cases; (d) enforce 1000-step or equivalent independent validation as part of the discovery certificate; (e) keep phase20 B only as baseline, C not adopted.
- **Preserve:** the 36-env frozen benchmark/manifest, independent 1000-step evaluator, fast consistency/precondition filters, generic hypothesis library, De Bruijn systematic exploration, and complete attempt logs.
- Production `phase17/` and Rust core unchanged; branch `research/phase21-incremental-latent-discovery`; frozen implementation `75b0fa4`; commits local only; **not pushed**.
