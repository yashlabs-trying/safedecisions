# 16 — Controlled Diagnostic Interventions (A–G)

All injections are **diagnostic oracle assistance**, never automatic-discovery performance. Audit code in `phase21_audit/interventions.py`, `fixes.py`; raw `raw/interventions.json`, `raw/intervention_E_expanded_grammar.json`, `raw/fixes_and_diagnostics.json`.

## Experimental matrix (27 deterministic hidden envs unless noted; budget500 unless noted)

| ID | Intervention | What is injected | Strict80 | Strict1000 | Main conclusion |
|---|---|---|---:|---:|---|
| A | Correct latent state supplied | Observe full internal state; no update rule | 24/27 | 19/27 | State representation explains majority but not 3 failures; observable rule synthesis still bottlenecks |
| B | Correct update mechanism supplied | Correct latent family+params+initial only (oracle candidate) | 24/27 | 19/27 | Initialization/composition mostly works; same 3 fail; no need for search |
| C | Correct candidate among decoys | Oracle hypothesis + first 12 generated decoys; legitimate experiments | 24/27 | 19/27 | Experiments can identify correct candidate for most; wrong boundary-effect models persist; no extra gain over B |
| D | Informative observations supplied | Oracle root-branch sequences exposing same-observed-state hidden context conflict; frozen/fixed engine | cnt_bonus: need_state at10 but fail; cnt_phase: need_state6, wrong init0, h80 3.75% | 0/2 | Information fixes trigger but not inference/effect/validation |
| E | Expanded grammar | Phase17 synthesis max_depth≥6 / max_candidates≥4 + oracle hypothesis | 25/27 | 20/27 | Fixes `mode_router`; counters still fail; grammar depth alone partial |
| F | Increased computation | Fixed stale latent map + 8 s cap; 30 s retries on timeouts | Fixed E/D: 22/27 (25 completed +2 timeouts) | Fixed E/D: 15/27 | Recovers KeyError and some timeout cases; balance/mode_router still fail with 30 s |
| G | Exact world model | Full-state deterministic reference transition, strict 1000-step rollout | — | 27/27 exact (1000/1000) | Execution/runtime sound; no numerical/resync issue; Rust core untouched; Phase19 GraphIR evidence retained |

## Detailed observations

### A. Full state exposed (oracle)
Earliest contradiction/need-state still detected; learned observed rules mostly match; failures `cnt_dev_bonus` (effect tree overfits), `cnt_ho_phase` (effect tree overfits), `mode_router` (clamped mode effect not in bounded effect hypothesis; `thpk1` rule empty/CONTRADICTED). In exposed A, success is 24/27 h80 and 19/27 h1000; even with no hidden state left, 3 failures remain, proving **observable rule synthesis/generalization** is an independent bottleneck.

### B. Correct update mechanism (oracle)
For the same 3, hypothesis generation is never invoked for the two counters in frozen code (need_state not recognized), while mode_router's oracle mode_cycle candidate is fitted but observed step effect fails synthesis; hence B 24/27, 19/27. For other 24, oracle hypothesis produces correct nested/initialized models; errors on `flag_dev_gate/prev_ho_pair/delay_*` still fail h1000 because observed rules overfit values (boundary), not because update/initial is wrong.

### C. Correct candidate among decoys
Putting oracle first plus 12 decoys in the candidate list (fitted top4 include oracle) still yields 24/27 and 19/27; experiment/validation chooses oracle for most but boundary cases still have wrong observed rules. The hypothesis-selection layer can identify a supplied correct candidate for simple parameter recovery; the remaining problem is experiment discrimination beyond short cache and observed-rule fit.

### D. Informative observations
- `cnt_dev_bonus`: oracle root sequences `inc×4, claim` and `inc×3, claim, claim` produce same observed v=4, action claim with outcomes v=5 vs v=4; need-state recognized at action10, first hypothesis at45, but validation/effect synthesis not solved (timed out; fixed wrapper also failed).
- `cnt_ho_phase`: corrected oracle root `tick,tick,collect` and `tick,collect,collect` make need-state recognized at6; engine selected `counter_inc_reset` with **wrong initial value 0 vs true1**; validated true? final selected no/h80 3.75%, h1000 false; wrong initial passed validation.
This proves the trigger gap is fixable with informative branch histories, but inference/validation must distinguish initial values and synthesize thresholded effects.

### E. Expanded grammar
`phase21_audit/interventions.py` monkeypatch raises synthesis max_depth/candidates; oracle B results: mode_router becomes 100% h80/h1000 with mode_cycle; totals 25/27 h80, 20/27 h1000. `flag_dev_gate`, `prev_ho_pair`, `delay_double/burst`, `mod_ho_accum5`, `mod_ho_gate4` still h1000 issues (proxies/boundary), and cnt_bonus/phase still untriggered/fail. Grammar expansion is necessary for one class but not sufficient.

### F. Increased computation
`FixedConstructor` recomputes node latent maps (fixes KeyError) and has 8 s cap: completed 25/27 E and D; genuine80 22/27 each, strict1000 15/27 each; timeouts `cnt_ho_balance`, `mode_dev_router`. With 30 s retries: D `prev_dev_repeat` succeeds h80/h1000; D `prev_ho_pair` succeeds h80 (not1000); balance and mode_router still fail (mode_router 14.45 s). Shows crashes/computation mask 4–6 recoverable cases, but main residual is logic/validation.

### G. Exact world model
Full-state reference model returns exact next state/acceptance for all 27 deterministic hidden envs under strict 1000-step schedule (27/27 complete). Phase19 already verified unchanged Rust GraphIR exact specs 8/8×1000 and 68/68 Rust tests. No execution-core defect; exact GraphIR driver binary not rebuilt in this audit (preserved), Python experimental latent representation plus `compile_graph_ir()` serialization used; runtime soundness independently corroborated.

## Combined-intervention caveat

A+B/C/E/F are not additive: full state + oracle hypothesis + expanded grammar still leave counter threshold/validation issues; exact reference fixes all only by supplying complete ground truth. The largest automatic lever remains better validation/experiment generation and observable-rule synthesis, not more computation.
