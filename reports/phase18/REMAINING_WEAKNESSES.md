# Remaining Weaknesses

1. **Hidden/latent arithmetic state:** V2 0/20; RALib native finite registers do not bridge; no generic observation abstraction or arithmetic theory. Original research.
2. **Rule/entity representation:** modular/polynomial and SQLite UNIQUE/relational constraints remain unresolved by Phase17 and only partially by cvc5; no entity/array lifting in our synthesis pipeline.
3. **Verification vs fidelity:** cvc5 verifies encoded properties, not reality; false SAFE/validated-corrupted and RL verifier dependence from Phase17-Q remain.
4. **Memory integration:** Stitch-style caching works on repeated curriculum, but no production persistent parser/store, no integrated drift invalidation; changed mechanisms still fail; pickle persistence unsafe.
5. **Economics/lifecycle:** RALib/JVM heavy; cvc5 optional offline solver; Stitch validation overhead; no full lifecycle/3× API evidence.
6. **Coverage/uncertainty:** V3 qualified coverage only66.7% at99.4% accepted accuracy, but correlated; hidden/relational failures not solved.
7. **Benchmark freshness:** V2 no longer fresh; V3 only36 envs and no worker integration; limited statistical evidence, especially rare failures.
8. **Composition/transfer:** no broad combined architecture; RALib+cvc5/Stitch combinations untested; negative-transfer validation imperfect.
