# cvc5 Failure Atlas

## CQ-01 Modular environment not fully resolved
- V2 mod_advance 5 envs; expanded grammar exact per-function for arithmetic (97.75% held-out), but only 1/5 complete 80-step. Residual failures: swap precondition `x!=y` at rare equal states, and some effects nullable/unsat across CEGIS examples.
- Root: grammar/search and precondition coverage, not absence of `mod`; additional boundary CEs/targeted equality probes needed.

## CQ-02 Coupled counters unresolved
- 0/4 complete; 84–86% accuracy; 4–12 unsat effect functions. Root: depth-2 per-function grammar lacks coupled state/condition construction; need deeper/grammar decomposition or arrays; CEGIS increased unsat due contradictions across rounds.
- Class: rule-language expressiveness / hypothesis-space expansion / solver search, not computational timeout.

## CQ-03 SQLite UNIQUE and multi-entity permissions
- SQLite 0/5 complete; permissions 1/5. cvc5 synthesized many effects/preconditions but failed relational/entity-indexed constraints and rare acceptance preconditions. Ground truth actual SQLite; no manual schema given. Entity parameter mapping/array select or sorted unique constraints absent from grammar.
- Class: representation/entity abstraction, verification, not solver failure.

## CQ-04 Bounded verification scaling
- Correct resource model >10 horizon unknown/timeouts with naive unrolling; corrupted model quick. Need inductive invariants / transition abstraction for long horizons.
- Class: computational/scalability and verification method.

## CQ-05 Model vs reality
- cvc5 unsat proof only proves encoded model property; wrong rules can be verified. No fidelity credit without independent traces. Must always pair with reality qualification.
