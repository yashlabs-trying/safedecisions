# 21 — API V1 Target Gaps

## Strict measured scorecard (no denominator changes)

| Metric | Release target | Phase21 E original B=500 | Conditional on constructed/emitted | Fresh sealed E B=500 | Target status |
|---|---:|---:|---:|---:|---|
| Automatic unfamiliar environment construction | 80%+ | 25/36 = **69.4%** (holdout 13/18=72.2%) | — | 14/32 = **43.8%** (holdout4/16=25%) | **FAIL** |
| Hidden-state discovery within declared scope | 90%+ | 20/27 = **74.1%** (holdout10/14=71.4%) | 24/27 oracle ceiling; 25/27 expanded oracle | 9/23 = **39.1%** (holdout3/12=25%) | **FAIL** |
| Strict open-loop horizon 80 consecutive steps | 80 steps | 25/36 complete (69.4%); transition acc 81.35% | 100% complete among constructed (by definition) | 14/32 complete (43.8%) | **FAIL** overall |
| Complete 80-step trajectory accuracy | 95%+ | **69.4%** of all requested envs | 100% truncated/constructed conditional | **43.8%** | **FAIL**; conditional trivially 100% |
| Individual transition accuracy | 99.95%+ | **81.35%** all steps (first80 81.35%) | among constructed successes 99.672% | 73.47% (first80 75.86%) | **FAIL** |
| Silent hallucinations | <0.1% | **12.88%** (4,328/33,614) | among constructed successes 0.328% | **17.19%** | **FAIL** |
| Useful prediction coverage | 90%+ | **93.37%** | — | **88.72%** | **PASS original / FAIL sealed** |
| Runtime LLM calls | 0 | **0** | 0 | 0 | **PASS** |
| Invalid adapter detection | 95%+ | not implemented/measured in Phase21 | — | not measured | **UNMET/UNKNOWN** |
| End-to-end computational savings | ≥3× | E slower than A/B (total CPU73.7 s vs39.8/20.7 s; 57.9 D) | — | E CPU366 s (timeout-laden) | **FAIL**; no savings demonstrated |
| Automatic knowledge accumulation | demonstrated | not implemented (no persistent memory) | — | none | **FAIL** |
| Unhandled crashes within qualified scope | 0 | **24 KeyError +10 timeouts** (34 error records) | fixed diagnostic: 2 timeouts/25 completed; still >0 | sealed28 KeyError+9 timeout | **FAIL** |

## Relationship between construction and trajectory targets

A 95% complete 80-step trajectory success target **cannot** be achieved on the same population if only 80% of environments can be constructed and the remainder cannot execute/abstain. There are two valid denominators:
- **End-to-end across all requested environments:** requires construction AND exact execution; current E is 69.4% original /43.8% sealed, far below95%.
- **Conditional on accepted/constructed environments:** 100% complete80 by definition because construction success is defined as exact complete80 (circular if used as end-to-end evidence); transition accuracy even among constructed successes is 99.672%, still below99.95%; hallucination 0.328% >0.1%. Must report both separately and never claim end-to-end95% from conditional success.

## Rare-failure statistical uncertainty

At n=36 original /n=32 sealed, cannot certify targets like silent hallucination <0.1% or zero crashes:
- E budget500 hallucination 4,328/33,614 =12.88% (Wilson 95% CI ~12.52–13.24%), clearly fails; construction success 25/36=69.4% (Wilson 53.1–82.0%); hidden discovery20/27=74.1% (Wilson 55.3–86.8%); sealed hidden9/23=39.1% (Wilson 22.2–59.2%), sealed construction14/32=43.8% (Wilson28.2–60.7%).
- Even zero observed crashes on 32/36 runs would only bound crash rate upper ~8–10%; here crashes are observed (24/1260 runs), so target fails directly. Establishing <0.1% requires >~3,000–5,000 clean runs or stronger verification; current sample is insufficient.

## What would move each target

1. **Construction/hidden discovery:** adaptive distinguishing-experiment generation + validation certificate (recover 7 proxies and trigger gaps); fix KeyError/timeouts; extend representation for delayed4/mod6/multi-action modes/compositions; improve observed-effect synthesis for threshold/clamp; validate on fresh sealed environments without parameter leakage. Diagnostic upper bound: fixed+8s 22/27; full-state/oracle24–25/27; exact27/27.
2. **80-step/1000-step/transition accuracy:** short-horizon validation + observed-rule boundary extrapolation; even constructed models need99.95% transition (current99.672% conditional).
3. **Silent hallucination/False-SAFE:** content-bound certificates, scope/coverage/dependency uncertainty, independent verifier/selective verification, non-validated hidden abstention; diagnostic monitor reduces false-SAFE 3,158→115 and hallucination12.9→0.46% at coverage75%; calibrated scope needed to keep coverage≥90%.
4. **Coverage:** avoid whole-model refusal while enforcing scope; probabilistic/UNKNOWN for stochastics; monitor tradeoff shows coverage risk.
5. **Adapter detection, knowledge accumulation, computational savings:** none implemented in Phase21; require separate engineering/research; E is currently computationally more expensive, not 3× cheaper.
6. **Crashes:** fix stale deferred latent map and cap/optimize candidate fitting; diagnostic wrapper raises E/D to22/27 and reduces crashes but 2 timeouts remain; zero-crash qualification needs more robust compute and testing.
