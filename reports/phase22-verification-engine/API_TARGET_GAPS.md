# API Target Gaps

## Phase 22 intermediate research targets vs measured results (budget 500; fresh qualification primary, historical regression noted)

| Metric | Current Phase21 evidence | Phase22 target | Best Phase22 measured | Verdict |
|---|---:|---:|---:|---|
| Fresh hidden-state discovery | 39.1% (sealed audit; this harness fresh A46.2%) | 70%+ | **B 53.8% (14/26)**; D/E/F 46.2% | **FAIL** |
| Fresh environment construction | 43.8% | 75%+ | **B 53.3% (16/30)**; A46.7% | **FAIL** |
| Strict 80-step completion | measure baseline | 85%+ | Historical max **72.2% (26/36)** B/D/E/F; fresh max **53.3% (16/30)** B | **FAIL** |
| Fresh strict1000 completion | 26.1% | 60%+ | **B/D/E/F 46.2% (12/26)** | **FAIL** |
| Silent hallucinations | 12.9% original | Below2% | Historical D5.0%/E5.15%; fresh B12.87%, E13.55% | **FAIL** |
| Useful prediction coverage | measure baseline | 85%+ | Historical B91.1/D88.8/E86.0; sealed B84.5/E69.9; fresh B80.6/E64.4 | **Mixed/Fail fresh** |
| Correct handling insufficient evidence | weak | 90%+ | Ambiguous zero-false-SAFE **0/3 historical, 0/2 sealed, 0/2 fresh** (E/F flag uncertainty but still emit wrong accepted); per-action uncertainty not sufficient | **FAIL** |
| Stale certificate detection | defective | 100% tested | **100% tested** E/F (rule mutation/cert tamper rejected `stale_certificate`); B/C/D0% | **PASS tested** |
| KeyError crashes | 24 | Zero | **B–F 0** in all suites; A 12/27/14 | **PASS for B–F**; A frozen still fails |
| Mandatory LLM calls | 0 | Zero | 0 (CPU-only, no paid inference) | **PASS** |

Also measured: timeouts remain B 3/3/3, C1/2/3, D1/2/2, E0/1/2, F0/3/4 at budget500 across historical/sealed/fresh (per-run3s cap); F fresh timeouts4. Correct refusal whole-model: 0 across configs; uncertainty_reason set on ambiguous but non-uncertain actions still emit wrong outcomes. Per-section raw numbers in `raw/`.

## Ultimate API V1 requirements (separate; no target denominator changes)

| API V1 metric | Target | Phase22 best measured | Status |
|---|---:|---:|---|
| Unfamiliar environment construction | 80%+ | Fresh53.3% (B), historical72.2% | **Fail** |
| Hidden-state discovery within declared scope | 90%+ | Fresh53.8%, historical77.8% (21/27) | **Fail** |
| Complete 80-step trajectory accuracy | 95%+ on qualified | Fresh53.3%, historical72.2% overall; conditional on construction trivially100% | **Fail end-to-end** |
| Individual transition accuracy | 99.95%+ | Historical overall81.6–85.6%, fresh55.7–70.3%; conditional on constructed ~99.7% | **Fail overall**; conditional still below99.95 |
| Silent hallucinations | <0.1% | Historical5.0–6.0%, fresh12.9–13.6% | **Fail** |
| Useful prediction coverage | 90%+ | Fresh max80.6% (B), historical B91.1/E86.0 | **Fail fresh/sealed uncertainty** |
| End-to-end computational savings | ≥3× | Not demonstrated; B original fit slow (432s fresh CPU); C–F fast fit cheaper but lower accuracy; no baseline savings | **Fail/unmet** |
| Zero mandatory LLM inference | 0 | 0 | **Pass** |
| Reliability / zero unhandled failures | zero crashes | B–F zero KeyErrors; timeouts remain (F fresh4 at budget500) | **Partial; fail timeouts** |

## Denominator and conditional clarification

- Construction target (80%) and complete80 trajectory target (95%) cannot both be met on the same population if construction<80%; we report end-to-end across all requested environments separately from conditional-on-constructed (which is 100% complete80 by definition) and conditional-on-emitted accuracy. Phase22 fresh B constructs53.3% and emits ~80.6% steps; its end-to-end 80-step completion is53.3%, not 95%. Historical best qualifies only 72.2% end-to-end. No target denominator changed.
- Rare-event targets (<0.1% hallucination, zero crashes) cannot be certified with n=30/32/36; observed rates directly fail; Wilson intervals for fresh success ~35–71% (B hidden 14/26) and hallucination ~12–14% wide. Even if zero observed in a future sample, >3,000–5,000 clean runs or formal verification needed.

## What would move targets

Adaptive verification budget allocation without fixed20% reserve; fix fresh mechanism gaps (monotonic counters trigger/effect synthesis, nonzero resets, delay4, mod6, mode+counter/flag+delay); calibrated stochastic/UNKNOWN policy achieving zero false-SAFE ambiguity without over-abstaining controls; stronger validation/certificate for observed-rule extrapolation; reduce timeout/original-fit slowness; all before API V1.
