# RALib Repository Audit

- Upstream: https://github.com/LearnLib/ralib, commit `599e3d5d3b6365fa9311db2d77056e2d3975e4fa` (2026-12-14), Apache-2.0.
- Build: Maven multi-module; `mvn -q -DskipTests package assembly:single` succeeded; 55.2 MB shaded jar; Java 27 + Maven 3.10.3 installed for experimentation.
- Actual implemented learners: SLλ / SL* register-automaton learning, symbolic decision trees, membership/conformance queries, register allocation, state discrimination, counterexample analysis, equality/inequality theories; CLI tools `iosimulator`, `class-analyzer`.
- Data-dependent behavior: finite parameterized input/output symbols with registers and equality/inequality guards. No arithmetic register updates (no increment/add state update); no general structured observation vectors/output alphabet; no latent arithmetic counters.
- Dependencies: LearnLib, Z3/JPF constraint solver, Maven ecosystem; native tests run locally. This is a Java library/framework, not a small embeddable algorithm.
- Paper-vs-code: the actual repository contains the SLλ/SL* implementations and theories inspected. Claims about arbitrary arithmetic/hidden-counter learning are not supported by available register theories.
- Integration complexity: high (JVM process, data-symbol abstraction, output alphabet mapping); no native Rust/Python API.
