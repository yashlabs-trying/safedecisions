# Phase 18 — Parallel Research, Implementation and Adversarial Qualification

**Coordinator branch:** `research/phase18-parallel-architecture-qualification` from `846f330`; worker branches `research/phase18-ralib` (`e355dcf`), cvc5 (`6efe0d7`), Stitch (`ffa31af`); combined candidate `research/phase18-combined-candidate` (`a0e7280`). No push.

## Executive verdict

None of the three repositories solves the independent Phase 17-Q weaknesses end-to-end. The strongest measurable contributions are **Stitch-style two-memory/caching** (60-env curriculum: cold 54/60 → parameterized/persistent 56/60; discovery actions 89.5→9.9; wall 4.86s→0.095s, with 74 negative-transfer rejections) and **cvc5 SyGuS** for modular arithmetic (V2 modular held-out accuracy 37%→97.75% with expanded grammar, 1/5 environments fully resolved) plus fast bounded/inductive verification of corrupted rules. **RALib** genuinely learns finite hidden-register/equality behaviors natively (padlock n=3/4/6/8 → 4/5/7/9 states; owned-resource 3 states), but has no faithful bridge to V2 hidden arithmetic/structured observations, resolves **0/20** V2 hidden cases, and does not expose a usable latent-counter theory; explicit finite counter learning exceeded 10 minutes at cap=4.

The fresh sealed V3 baseline is **14/36 (38.9%)** exact 80-step, with role/versioned mechanisms 100%, poly_counter 0/6, token_bucket 0/6, priority 2/6, relational SQLite 0/6. A combined cvc5+Phase17 selector improves an 18-env arithmetic/role/token subset from **6/18 to 7/18** exact80, with poly/token mean accuracy 88.5%/96.25% (but not 100%). Stitch memory was not integrated into V3 due time; other combined configurations are UNTESTED/BLOCKED.

**API V1 remains NO GO.**

## Direct answers

1. **Greatest measurable improvement:** Stitch-style memory/caching for repeated mechanisms (cost/observation efficiency); cvc5 for modular numerical rule synthesis; RALib for natively learned finite hidden registers, not V2.
2. **Best hidden-state discovery:** RALib natively for finite hidden-register/equality; **0/20** V2 hidden solved; no winner for arithmetic latent state.
3. **Best unfamiliar mechanism discovery:** cvc5 expanded SyGuS (modular accuracy 37→97.75%, 1/5 full); tied with Phase17 for simple visible rules.
4. **Best strict 80-step:** Phase17 baseline on V3 14/36 (38.9%); combined cvc5 selector 7/18 (subset) vs6/18 baseline. No repository broadly improves strict80; Stitch only reduces cost.
5. **Hallucination reduction at useful coverage:** not demonstrated by any track; cvc5 verification checks model properties, not model-reality fidelity; RALib/Stitch no integration into SafeDecisions uncertainty boundary.
6. **Knowledge accumulation:** Stitch-style two-memory (with validation/caching) is the only track with real observation/time savings; Stitch abstraction itself added only 1.647× rule-library compression and did not outperform parameterized caching.
7. **Computational savings:** Stitch memory ~51× wall and ~9× discovery-action reduction on repeated curriculum; cvc5 optional offline synthesis cost ~0.07–2.2s/env on failure subset; RALib/JVM native tests 2–3s and 200–300MB.
8. **Unnecessary mechanisms:** direct embedding of RALib/JVM, unrestricted cvc5 as runtime dependency, Stitch abstraction without semantic validation/Graph IR translation, any LLM.
9. **Reimplement in Rust:** minimal finite-register/equality state-prefix ideas (RALib-inspired), compact modular/threshold/relational SyGuS/CEGIS patterns (cvc5-inspired), bounded verification/invariant checks, and two-memory persistent mechanism store (Stitch-inspired). Do not copy full upstream engines.
10. **External dependencies:** cvc5 may remain optional offline research tool/wheel; Stitch may remain optional research tool or be reimplemented minimally; RALib optional research tool only.
11. **Combining successful mechanisms:** limited positive evidence: cvc5+Phase17 selector improved V3 arithmetic/role/token subset 6→7/18 and raised accuracy; no evidence for full E–H combinations, RALib+cvc5, or Stitch+cvc5 integration.
12. **Compared with Phase17-Q:** baseline V2 remains 46.7% construction/47.5% strict80; no track improved those full metrics. V3 gives additional unseen evidence: 38.9% baseline, combined subset 38.9% (7/18) with higher conditional accuracy but not release-level.
13. **Reliably construct unfamiliar environments?** No. V3 baseline 14/36; combined subset 7/18; hidden 0/20; SQLite UNIQUE 0/5; modular 0/5 baseline; only narrow hand-selected families pass.
14. **Reliably simulate 80 steps?** No generally; V3 exact80 14/36 (38.9%); combined subset7/18; Phase17 V2 open-loop47.5%.
15. **Maximum demonstrated reliable horizon:** no new general horizon; Phase17-Q exact control 10,000; successful V2 models 36/48 at 10k; V3 evaluation only 80 steps; cvc5 verification proofs bounded/small or inductive for specific models.
16. **Five biggest remaining weaknesses:** (1) hidden/latent arithmetic state/bridge; (2) limited rule/entity representation (SQLite constraints, coupled counters, polynomials); (3) verification/fidelity separation, false SAFE/RL verifier dependence; (4) persistent memory not integrated into production discovery or safe serialization; (5) computational/economic scaling and full lifecycle.
17. **Original research required:** latent-state representation/inference and generic observation abstraction; scalable compositional program induction with entity/relational reasoning; verification of model fidelity vs property proofs; calibrated uncertainty/coverage; memory promotion/invalidation theory.
18. **Distance to commercial API:** far; API V1 NO GO. Core remains strong; research mechanisms are optional components needing integration/qualification.

## Scorecard (see `COMPARATIVE_SCORECARD.md`, `scorecard.json`)

| Metric | Phase17 baseline | RALib | cvc5 | Stitch |
|---|---:|---|---|---|
| V2 construction |56/120 (46.7%)|NOT TESTED/BLOCKED (0/20 V2 hidden)|3/19 failure-env resolved; no full construction|NOT TESTED on V2|
| Strict80 |57/120 (47.5%)|NOT TESTED|V2 failure subset (no end-to-end)|curriculum only; no V2|
| Hidden |0/20|0/20 V2 direct; native padlock 4/5/7/9 states|n/a|n/a|
| Modular |0/5|n/a|1/5 resolved; 97.75% accuracy|n/a|
| Coupled |0/4|n/a|0/4 resolved;84.06%|n/a|
| SQLite UNIQUE |0/5|n/a|0/5 resolved;84.5%|n/a|
| Permissions |0/5|n/a|1/5 resolved;95.25%|n/a|
| Knowledge |absent|not implemented|n/a|memory reuse52/60; actions89.5→9.9; wall4.86→0.095s|
| Economics |workload-dependent|Java/JVM heavy|offline solver|~51× repeated-curriculum wall|
| Verdict |baseline|ADAPT SELECTED / NO GO direct|ADAPT SELECTED / OPTIONAL OFFLINE|CONDITIONAL GO memory; Stitch optional|

## Final verdicts

- RALib: **CONDITIONAL GO** (adapt finite-register ideas; keep optional; no V2 hidden claim).
- cvc5: **CONDITIONAL GO** (optional offline modular synthesis/bounded verification; not mandatory runtime).
- Stitch: **CONDITIONAL GO** (two-memory + exact/parameterized cache); Stitch itself optional.
- Combined experimental architecture: **CONDITIONAL GO** for the cvc5+Phase17 selector subset; all other combinations UNTESTED/BLOCKED.
- API V1: **NO GO**.
