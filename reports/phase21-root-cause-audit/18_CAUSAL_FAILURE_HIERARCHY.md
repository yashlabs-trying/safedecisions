# 18 — Causal Failure Hierarchy

```
Incorrect long-horizon / false-SAFE prediction
  ├─ A. Missing latent state not represented at prediction time
  │    ├─ Same-observed-state/action conflict never detected (monotonic visible counters; cnt_bonus, cnt_phase)
  │    │     └─ Continuous De Bruijn exploration never restarts/branches to revisit a visible value with different hidden state
  │    ├─ Detected but implementation crash/timeout before adoption (inter flags, balance; KeyError stale map)
  │    ├─ Detected, candidate wrong proxy accepted/rolled back (mode cases)
  │    └─ Detected, correct update supplied but observable effect threshold not synthesized / validation misses init (oracle A/B failures)
  ├─ B. Incorrect latent proxy / boundary-overfit observed rules
  │    ├─ Validation suite uses only fresh sequences from generic cache max_len=4; shortest distinguishing sequences are 6–8 (7 proxies) or 11 (mod_gate4)
  │    ├─ No behavioural-equivalence/uniqueness certificate; candidate can self-certify on short sequences
  │    ├─ Observed-effect decision trees overfit finite value ranges (numeric generalization)
  │    └─ No long-horizon/boundary coverage required during validation
  ├─ C. Verification/certificate failure
  │    ├─ `SURVIVED` from finite evidence; `validated_latent_discovery` self-attested boolean
  │    ├─ No content hash / validation scope / version / dependency check at prediction time
  │    ├─ No independent verifier; 111 false-SAFE in validated models; mutation test retains accepted/SURVIVED
  │    └─ Partial visible model emits predictions even when latent discovery failed (no whole-model UNKNOWN)
  ├─ D. Ambiguity / stochasticity
  │    ├─ Deterministic template-only library; no uncertainty/probability representation
  │    ├─ No stochasticity/identifiability gate; 0/21 correct whole-model refusals, 104 false-SAFE at E500
  │    └─ Randomness vs missing state not distinguished
  └─ E. Implementation / computation
       ├─ 24 KeyError from stale deferred latent node map (phase21/engine.py:898-907,1148-69)
       ├─ 10 timeouts at 2.5s cap (candidate refit/synthesis dominates; D6/E4)
       └─ Corrected wrapper recovers some cases only; balance/mode_router still logic failures
```

## Shared root causes

1. **Short-horizon evidence/validation is treated as sufficient for long-horizon/boundary correctness.** This single root explains pass80/fail1000 proxies, boundary effect overfits, `mod_ho_gate4` aliasing, and much of the 111 validated false-SAFE. It also unifies "wrong proxy", "observed rule overfit", and "invalid certificate."
2. **The trigger for latent need is tied to exact same visible (state, action) repetition.** Along a continuous monotonic trajectory, hidden counters never revisit visible values with different hidden states; need_state is not recognized, so the correct latent representation available in the library is never searched. Informative branching repairs detection but not inference/validation.
3. **No independent/calibrated uncertainty/certificate layer.** Even when construction is wrong, predictions are emitted as accepted; stochastic ambiguity is not handled; certificate self-attestation persists from Phase19. This is the safety/API gap independent of discovery accuracy.
4. **Engineering defects** (stale latent map, long candidate refits/timeouts) are significant but account for a minority (~2–4 of 27 hidden, 34/1260 error records); fixing them alone cannot bridge to 90% hidden discovery or <0.1% hallucination.

## Not root causes (ruled out)

- **Runtime/simulation core:** exact reference 27/27×1000; Phase19 GraphIR 8/8×1000 and Rust68/68; no numerical error propagation.
- **Incorrect adapters/environment interface:** hidden ground truth never leaked to learner; inputs/outputs consistent; no evidence mismatch in traces.
- **Purely mathematical unrepresentability:** all seven undiscovered hidden cases are covered by compact templates except mode clamp effect; Oracle B solves 24/27; expanded grammar 25/27; most failures are discoverability/validation/trigger, not impossibility.
- **Insufficient observations alone:** success curve saturates; 500 vs100 actions adds few discoveries; full-state/oracle ceiling with same budget 24–25/27.
- **Conflation of refusal with accuracy:** primary metrics require complete emitted exact trajectories; D/E gains are not blanket refusal (coverage93.4% at B500). C's low hallucination is coverage-gating and not construction progress.
