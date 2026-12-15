# cvc5 Repository Audit

- Upstream: https://github.com/cvc5/cvc5, commit `c38100ea43f934281ac9940788473c6ebd622a13` (2026-12-14), modified BSD license. Python wheel cvc5 1.5.0 for macOS arm64 was used (44 MB isolated venv); no C++ build performed.
- Actual capabilities verified: SMT solving (quickstart sat/unsat, unsat core), SyGuS function synthesis (`sygus-fun` max/min), integer/LIA arithmetic, booleans, bitvectors, arrays, incremental solving, timeout options.
- cvc5 is a solver, not a world-model constructor. It can synthesize expressions from a specified grammar and check bounded/unbounded transition-system properties; it supplies no observation interface, abstraction discovery, entity mapping, or environmental learning.
- Practical integration requires a generic grammar, action/effect encoding, counterexample pipeline, and translation of synthesized terms to Graph IR. Those are our experimental additions; cvc5 itself is not executed in the SafeDecisions runtime.
- Dependencies: Python 3.15 + cvc5 1.5.0 wheel; optional external dependency. No LLM/API.
