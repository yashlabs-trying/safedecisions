# 06 — Representability versus Discoverability (Controlled Interventions)

All experiments below are **diagnostic oracle assistance**, not automatic discovery performance. They run frozen Phase21 constructors/evaluators only with explicitly injected information and are kept in audit wrappers (`phase21_audit/`); frozen files were not modified. Raw: `raw/interventions.json`, `raw/intervention_E_expanded_grammar.json`, `raw/fixes_and_diagnostics.json`.

| Intervention | Diagnostic supplied | Scope | Strict80 success | Strict1000 complete | Key failures remaining |
|---|---|---|---:|---:|---|
| A — correct latent state supplied | Observe full visible+hidden state; no update rule given; run E B=500 | 27 deterministic hidden | **24/27** | **19/27** | cnt_bonus, cnt_phase, mode_router |
| B — correct update mechanism supplied | Oracle hypothesis (correct family+params+initial) only; run E B=500 | 27 | **24/27** | **19/27** | same 3 |
| C — correct candidate among decoys | Oracle hypothesis + 12 wrong decoys; run E B=500 | 27 | **24/27** | **19/27** | same 3 (legitimate experiments can select correct candidate for others) |
| D — informative observations supplied | Oracle root-branch sequences chosen to expose hidden context conflict; run E/fixed diagnostics | cnt_bonus, cnt_phase | 0/2 | 0/2 | bonus need-state recognized at10 but timeout/failed; phase need-state6, selected wrong init (h80 3.75%) |
| E — expanded grammar | Phase17 synthesis max_depth≥6 / max_candidates≥4, oracle hypothesis supplied | 27 | **25/27** | **20/27** | fixes mode_router (100% h80/h1000); cnt_bonus/cnt_phase still fail (trigger/effect); 7 proxies still fail1000 |
| F — increased computation | Fixed deferred-latent bug + 8 s cap (all 27), then 30 s retries on timed-out cases | 27 | fixed E:22/27, D:22/27 (25 completed +2 timeouts each) | fixed E:15/27, D:15/27 | balance & mode_router still timeout; 30 s retries: D repeat yes, pair strict80 yes/h1000 no, balance/mode_router fail |
| G — exact world model | Full-state deterministic reference transition; strict open-loop 1000 | 27 | — | **27/27 exact (1000/1000)** | none; Rust core unchanged; Phase19 exact GraphIR 8/8×1000 and Rust 68/68 retained |

## A–C: what remains when representation/update is given

Even with full state (A) or the exact latent hypothesis (B/C), **24/27 h80 and 19/27 h1000** is the ceiling for the current pipeline on this benchmark. The three failures are not latent-state representability:

- `p21_cnt_dev_bonus`, `p21_cnt_ho_phase`: observed action effect depends on a latent threshold; in A/B the engine either never triggers latent search (frozen trigger) or overfits/fails to synthesize the thresholded observed effect from limited evidence. With informative root observations, need-state triggers but candidate initialization/validation fails; default trigger remains first blocker.
- `p21_mode_dev_router`: latent mode update is representable, but observed `step` effect has mode-dependent delta + clamping; bounded synthesis below Experiment E depth overfits/omits it. Expanded grammar fixes it.

C shows the hypothesis-selection layer itself can identify a supplied correct candidate for most cases, so ordinary targeted experiments plus validation are enough for simple parameter recovery—but short-horizon probes still allow proxy selection/overfit, and boundary effects persist.

## D: informative observations

Oracle root branches made hidden counter need-state recognizable (`need_state` 10 and 6), confirming the trigger gap. However, informative observations did not automatically yield a correct model: `cnt_dev_bonus` timed out/validation failed; `cnt_ho_phase` selected wrong initial value (0 vs true1) and failed h80 (3.75%). Information helps detection but current inference/effect/validation is still not sufficient.

## E: expanded grammar

Expanded synthesis fixes `mode_router` but not the two counters, so grammar depth is one issue, not the dominant one. The general expression class still lacks robust conditional/arithmetic templates for thresholded effects and extrapolation; the frozen precondition filter is deliberately simple and rejects some richer guards.

## F: computation vs algorithm

The stale latent-map bug and 2.5 s cap accounted for a material subset: corrected diagnostic wrapper (recompute latent maps against current nodes; 8 s cap) yields E/D 22/27 genuine80 and 15/27 strict1000 (25/27 completed +2 timeouts), up from E 20/27/13 and D 18/27/12. Retrying with 30 s recovers two D previous-action cases but not balance/mode_router, which fail on model logic/grammar after completion. **Implementation fixes are worth ~2–4 discoveries; they do not remove the main validation bottleneck.**

## G: execution soundness

Exact models roll out 1000/1000 on all 27 deterministic hidden environments; evaluation has no resynchronization; Phase19 GraphIR exact 8/8×1000/1000 and Rust core 68/68 tests remain valid. **Runtime execution is sound**; residual failures are entirely in model construction/validation/uncertainty.

## Representability verdict

- **Representation language** covers most compact hidden mechanisms: 24/27 solvable when state or update supplied; expanded grammar 25/27.
- **Discoverability** is the binding constraint: supplied-state/update ceiling 24–25/27, while automatic frozen E reaches 20/27 on the original benchmark and only 9/23 on fresh sealed environments; long-horizon persistence wastes more (13/27 original, 6/23 sealed).
- **Observable-rule synthesis/generalization** is a real independent limitation for thresholded/clamped effects and hidden effects under partial evidence, not just latent-state search.
