# cvc5 Scalability

- SyGuS with bounded depth grammar: 60 environment-variant synthesis runs in 46.5s total; 0 timeouts at 300ms/function. Most per-function solving <10ms; expanded modular grammar can synthesize `mod_total (+ k v) M` immediately when boundary constants are included.
- Increasing constants and grammar depth increases candidate space; unsat counts rose with CEGIS added counterexamples (e.g., coupled 4→12, entity 4→20), showing diminishing return in this fixed grammar.
- Bounded verification: correct resource horizon 10 0.32s; >40 timeout at 1.5s; corrupted counterexample horizons up to1000 0.62s; SQLite horizon80 0.026s. Inductive proof instant.
- cvc5 Python wheel 44MB; solver CPU-first; no GPU/paid API. It is impractical as a mandatory runtime dependency for every SafeDecisions transition; optional offline synthesis/verification is realistic.
- No entity-indexed/array grammar experiment completed; SQLite constraints likely need relational/array encoding and action-parameter lifting.
