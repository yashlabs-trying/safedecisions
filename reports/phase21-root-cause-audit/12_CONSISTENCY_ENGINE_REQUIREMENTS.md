# 12 — Consistency Engine Requirements and Diagnostic Monitor Classification

## Purpose

Evaluate whether a separate consistency/verification engine would substantially improve reliability, using diagnostic monitoring only (no production architecture added). Tested monitors:

1. Independent physical invariants/conservation rules.
2. Constraint monitoring on predicted/observed transitions.
3. Competing-model disagreement (candidate set predictions).
4. Dependency-aware uncertainty (latent/precondition/effect statuses).
5. Selective reality verification (fresh real probes on suspicious states).
6. Validation-scope enforcement (abstain outside fitted/validated scope).
7. Checkpoint restoration/replay to detect inconsistent histories.

## Diagnostic classification of remaining false-SAFE errors (E budget 500, 3,158)

| Class | Count / approximate share | Evidence |
|---|---:|---|
| 1. Detectable internally (invariants/constraints/model self-consistency) | **0 confirmed** in this benchmark | No behavioral invariants supplied in benchmark (empty); deterministic models emit self-consistent predictions; no internal conservation laws; exact execution sound. Internal checks alone would not catch wrong rules. |
| 2. Detectable through competing hypotheses | **111 (3.5%)** definitely; potentially ~111 + boundary/effect 55 + proxy56 = 111 validated-latent cases; all seven pass80/fail1000 proxies have correct/competing candidate or a shortest distinguishing sequence 6–11 actions | Oracle candidate insertion (Experiment C) gives 24/27 h80/19/27 h1000; candidate-vs-true BFS finds counterexamples. Internal monitors must actively compare candidates on long/boundary sequences, not just current short cache. |
| 3. Detectable only through external observations | **~3,043 (96.4%)** = 2,939 missing latent + 55 boundary/effect + 4 control observable + 104 stochastic? For proven detection, 104 stochastic requires repeated experiments to identify randomness; 2,939 require additional real probes to distinguish hidden mechanisms/values | Full-state/oracle experiments and BFS show need new action sequences; no internal invariant pinpoints them. |
| 4. Not identifiable with available evidence | **104 stochastic (3.3%)** fundamentally (probabilistic model possible but deterministic exactness impossible); plus possibly longer unbounded hidden proxies if horizons unbounded | Stochastic ambiguous behavior; no deterministic model can predict exact accepted transitions; uncertainty must be returned. |

Overlapping: missing latent (2,939), stochastic (104), wrong proxies (56), observed-rule boundary (55), control (4). A consistency engine can move only the 111 validated-model errors (and some proxy errors if it forces candidate disagreement monitoring) from trusted to flagged; most false-SAFE arises from models that are not validated latent and should not be marked safe/emitted without scope.

## Effects of concrete diagnostic monitors

- **Non-validated hidden/ambiguous abstention monitor** (reported in `10_FALSE_SAFE_AND_VERIFICATION.md`): false-SAFE 3,158→115 (-96.4%), hallucination 12.88%→0.46%, coverage 93.37%→75.00%, accuracy 81.35%→74.65% (all steps), precision among emitted 99.54%. It mainly increases refusal/abstention rather than improving construction; still 115 false-SAFE remain from validated wrong proxies/control and boundary effects.
- **Validation-scope enforcement** (e.g., require coverage of observed variable boundary/threshold constants and latent-update action pairs before emitting) would flag cap/threshold boundary errors (`flag_dev_gate`, `mode_gate`, `delay_double`), but requires a coverage representation not present; internal fit alone cannot identify missing boundary values.
- **Competing-hypothesis disagreement monitor** could have flagged wrong-family proxies (`mode_gate/four/accum`) if the correct/alternative candidate remained in the pool; but the frozen pool often retains top4 and short-cache signatures, so without new long sequences disagreement isn't detected. With oracle candidate supplied, still some boundary-effect cases fail.
- **Selective reality verification** at test time could detect all external-detectable errors but costs real interactions (violates low-cost target if indiscriminate); best targeted at high-uncertainty/boundary/high-disagreement predictions.
- **Checkpoint restoration/replay** provides no new information for deterministic worlds; useful for debugging/counterexample reproduction, not primary error reduction.
- **Constraint/invariant monitoring** would help if benchmark/spec provides domain invariants; original benchmark has none (invariant list empty), so 0 errors detected internally. On sealed benchmark invariants also empty.

## Verdict on dedicated consistency engine

A separate consistency/verification engine would **substantially reduce emitted false-SAFE/hallucination at the cost of coverage/refusal** (diagnostic monitor cuts false-SAFE ~96% while coverage falls from 93% to 75%), and is necessary for safe API claims, especially if gating on non-validated/unidentified models, scope-bound certificates and content-bound validation are enforced. However, **it does not fix genuine construction capability**: it cannot recover the 20%+ hidden mechanisms that were never discovered, resolve wrong proxies whose distinguishing sequence was never generated, fix the counter trigger, or fix stochastic correctness. It is an essential safety/uncertainty layer plus requires algorithmic acceptance/experiment improvements, not a substitute for them.

Requirements if implemented:

1. Content-addressed model/rule certificate bound to AST, latent initial/update, evidence IDs, validation scope, version, verifier.
2. Explicit scope: observed state coverage, boundary/extrapolation flags, latent-validated flag, horizon validated, stochasticity status.
3. Prediction-time gate: abstain/UNKNOWN when outside validated scope or certificate invalid/mutated; never mark unvalidated hidden models SAFE.
4. Dependency-aware uncertainty propagation across observed/latent/derived rules.
5. Competing-candidate disagreement monitor + active selective reality checks for high-disagreement high-impact predictions.
6. Independent evidence verifier: external observations, not self-consistency; no self-certification.
7. Calibrated probabilistic/UNKNOWN output for identifiable stochastic vs unidentifiable cases.
