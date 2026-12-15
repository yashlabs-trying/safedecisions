# Final Verdict — Phase 18

## Answers

1. **Greatest measurable improvement:** Stitch-style two-memory/caching (curriculum 54→56 complete, discovery actions89.5→9.9, wall4.86→0.095s) and cvc5 modular arithmetic (37.0→97.75% held-out, 1/5 exact) / bounded verification; RALib finite hidden registers natively but no V2 hidden bridge.
2. **Best hidden-state:** RALib natively for finite hidden-register/equality (padlock n=3/4/6/8 →4/5/7/9 states; owned resource3); **0/20 V2 hidden** resolved; no arithmetic counter.
3. **Best unfamiliar mechanisms:** cvc5 (modular, thresholds, bounded relational verification) within narrow grammar; Phase17 remains better for simple visible roles/versioning.
4. **Best strict80:** No repository broadly improves V2 (57/120); Phase17 baseline on V3 14/36; cvc5+Phase17 selector improves an 18-env V3 subset 6→7/18; Stitch only cuts cost.
5. **Hallucination without excessive abstention:** not demonstrated; no integrated uncertainty improvement; cvc5 property proofs are not fidelity; Stitch validation helps negative transfer but not general coverage.
6. **Knowledge accumulation:** Stitch-style memory prototype only; persistent reuse52/60,9× fewer discovery actions, 74 negative-transfer rejects; Stitch abstraction 1.647× library compression, no beat over parameterized caching.
7. **Greatest computational savings:** Stitch memory ~51× wall/9× actions on repeated curriculum; RALib/JVM and cvc5 offline overhead make them unsuitable mandate.
8. **Unnecessary mechanisms:** embedding full RALib/JVM, mandatory cvc5 runtime, Stitch abstraction as unvalidated knowledge, any LLM/environmental reasoning.
9. **Reimplement in Rust:** minimal finite-register/equality learner, modular/threshold/relational synthesis+CEGIS, bounded verification, two-memory store with safe serializer and adversarial promotion.
10. **Remaining external:** cvc5 optional offline; Stitch optional research/compression; RALib optional research. No mandatory external runtime.
11. **Combining:** cvc5+Phase17 selector gave small V3 subset improvement (6→7/18 exact; poly/token accuracy jump); other pairs/full combos **UNTESTED/BLOCKED**. No additive claim.
12. **Vs Phase17-Q:** no improvement of full V2 46.7%/47.5%; V3 adds fresh evidence 38.9% baseline, combined subset38.9% (7/18), hidden/modular/SQLite remain weak.
13. **Reliably construct unfamiliar environments?** No.
14. **Reliably simulate unfamiliar 80 steps?** No.
15. **Maximum reliable horizon:** Phase17-Q controlled exact models 10,000; discovered V2 successful 36/48 at10k; V3 only80 (14/36). Research tracks did not extend general horizon.
16. **Five weaknesses:** hidden arithmetic/bridge; representation/entity/relational constraints; verification/fidelity and false SAFE/RL trust; integrated persistent memory/invalidation; economics/full lifecycle and data efficiency.
17. **Original research:** latent-state representation and generic observation abstraction; scalable compositional program induction; model-fidelity verification and calibrated uncertainty; memory promotion/invalidation theory.
18. **Commercial API distance:** far; API V1 NO GO.

## Ratings (subjective /10)

Core simulation **9**; hidden-state **2** (RALib native finite registers but V2 0/20); unfamiliar mechanism discovery **5** (cvc5 partial); strict80 **4**; hallucination/uncertainty **3**; knowledge accumulation **6** (prototype only); economics **5**; combined architecture **4**; API V1 **2**.

## Separate verdicts

- RALib: **CONDITIONAL GO** (adapt selected finite-register/CE ideas; optional; NO GO direct/V2 hidden claim).
- cvc5: **CONDITIONAL GO** (optional offline synthesis/verification; NO GO mandatory runtime).
- Stitch: **CONDITIONAL GO** (adapt two-memory/caching; Stitch itself optional; NO GO direct knowledge-accumulation claim).
- Combined experimental architecture: **CONDITIONAL GO** only for cvc5+Phase17 selector subset; all other combinations UNTESTED/BLOCKED.
- API V1: **NO GO**.

All raw results, upstream commits, licenses, environment generators/oracles, learned automata, synthesized rules, abstractions, invalidated adapters, counterexamples, resource measurements and reproduction commands are committed on the isolated branches. Nothing pushed.
