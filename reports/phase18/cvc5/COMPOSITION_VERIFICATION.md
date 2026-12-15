# cvc5 Compositional and Bounded Verification

Raw: `research/cvc5/raw/verification.json`.

## Resource invariant `res >= 0`

- Correct resource transition model: bounded check unsat (no violation) at horizon 10 in 0.32s; horizons 40/80/100/250/1000 returned unknown (TIMEOUT) at 1.5s with our direct unrolling. Inductive invariant step `0<=res<=5` proved unsat in 0.00044s (inductive proof, not bounded unrolling).
- Corrupted rule allowing spend at res=0: sat at every horizon; time grows from 0.005s at 10 to 0.62s at 1000, producing a concrete bounded counterexample. So symbolic verification detects a bad rule composition/invariant violation efficiently, but our naive bounded encoding doesn't prove long horizons.

## SQLite UNIQUE constraint model

- Correct model enforcing qty0 != qty1: unsat up to horizon 80 (0.001–0.026s), no violation.
- Corrupted model permitting duplicates: sat at 10/40/80 (0.001–0.008s), concrete counterexample. This can verify a stated constraint model and expose rule interactions, **if** the transition model is encoded.

## Critical distinction

These are proofs/refutations about the **encoded model**, not evidence that the model matches reality. A wrong learned model can be formally verified. cvc5 does not solve fidelity; it can only provide strong property checks for rules already represented. For long horizons our unrolling timed out on correct models; inductive invariants or better transition encodings are required.
