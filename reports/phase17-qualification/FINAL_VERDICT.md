# Final Independent Verdict — Phase 17-Q

## Direct answers

1. **Are Phase 17 reported results genuine and reproducible?** **Yes as measurements** (reproduced identically in disposable copy), but several are narrow, resynchronized, or blanket-refusal results rather than general environmental intelligence.
2. **Is world construction genuinely automatic?** **No broadly**; 56/120 (46.7%) new V2 environments exact on two 80-step resynced tests; deterministic generic AST synthesis, zero hardcoded family rules, but 0/20 hidden, 0/5 modular, 0/5 SQLite-UNIQUE, 0/4 coupled counters, 0/5 multi-entity permissions.
3. **Does it operate without LLMs?** **Yes — zero LLM/API calls.**
4. **Can it learn previously unseen environmental mechanisms?** **Partially** (15/30 unseen category; delayed/reversible/rare/cascade/trigger good; square 2/5; mod 0/5; stochastic 0/5 correctly UNKNOWN).
5. **Can it construct unfamiliar environments without manual behavioral adapters?** **Only narrow flat fully observed compact scope**; hidden/partial and complex real software fail.
6. **Accurate open-loop 80 steps?** **57/120 (47.5%) overall**, 52/56 (92.9%) conditional on development-successful models; target 95% failed.
7. **Maximum demonstrated reliable horizon?** Exact control 10,000; discovered successful non-real 38/48 (79%) complete at 1,000 and 36/48 (75%) at 10,000; first errors median 127.5; reliability is not long-horizon general.
8. **Silent hallucination at meaningful coverage?** 4.0% resynced at 81.4% coverage; 11.4% open-loop at 80.9% coverage; hidden accepted 16.8% at 100% coverage; far above <0.1% target.
9. **Knowledge accumulation/transfer?** **Not implemented in pipeline**; 0.973× curriculum improvement, no warm starts; transfer module unintegrated; original 15/15 negative synthetic transfer does not translate to automatic safe accumulation.
10. **Complete system cheaper than direct execution?** Workload-dependent; in-memory direct is cheaper (no break-even); actual SQLite/filesystem break-even ~38/~274 80-step trajectories with amortized 20×/63× in benchmark interface; not general 3×; git/coupled time out.
11. **Five biggest remaining weaknesses:** hidden/latent state (0/20); limited rule/state representation for modulo/nonlinear/relational constraints and multi-entity; verification overconfidence/false SAFE & verifier dependence; no persistent knowledge/memory accumulation; long-horizon rare/dynamic errors & scalability/timeouts.
12. **Which require original research?** Latent/hidden-state abstraction and history inference; richer/scalable program induction (mod/nonlinear/relational/entity); calibrated epistemic uncertainty/coverage guarantees; compositional causal verification.
13. **Which are conventional engineering?** Persistent two-memory store/promotion/invalidation; mandatory verifier plumbing; caching/parallelism/timeouts; planner valid-action support; runtime/benchmark infrastructure.
14. **Which research architectures still necessary?** OHCAM (hypothesis-space/latent expansion) **yes**; Popper+Stitch (richer scalable executable rule induction) **yes but extend existing synthesizer rather than duplicate**; CEGAR+Kani (abstraction refinement + bounded verification) **yes for hidden/composition/long-horizon**; two-memory **yes but currently absent, highest engineering priority**.
15. **Distance from API V1?** **Far: NO GO.** Core simulation GO; narrow non-LLM visible-scope construction/adapter falsification CONDITIONAL GO; 80-step/long-horizon broad, knowledge accumulation, hallucination targets, general economics NO GO. Requires another architecture/engineering phase and re-qualification.

## Measured bottom line vs Phase 17 claims

- Original Phase 17: 118/120 frozen, 11/12 unfamiliar activation, 30/30 invalid adapters, 20/20 polarity, 18/18 10k exact, 0/3000 false SAFE, 6/6 drift repair, 15/15 negative transfer, 78/78 RL contamination, 6/6 reward hack, 68/68 core.
- All reproduced; however on new independent 120-env V2: **56/120 construction**, **57/120 open-loop complete 80**, **0/20 hidden**, **36/48 10k among successes**, **0/3000 false SAFE only via 0% coverage blanket refusal**, **validated corrupted false SAFE 100% on 715 rejected queries**, **RL wrong admission without verifier**, **no memory improvement**, **silent error 4–11%**.
- The system is a useful bounded research prototype for compact visible-state rule discovery and falsification with unchanged fast Rust core; it is **not** general automatic environmental discovery, long-horizon trustworthy simulation, or API V1 ready.

## Subjective ratings (out of 10)

Core simulation **9**; automatic unfamiliar construction **5**; non-LLM mechanism discovery **6**; 80-step open-loop **5**; long-horizon **6**; knowledge accumulation/transfer **1**; hallucination/uncertainty **4**; adapter falsification **7**; RL admission **4**; economics **5**; API V1 readiness **3**. These are subjective summaries; measured tables above govern.

## Separate verdicts

- Core simulation: **GO**.
- Automatic unfamiliar environment construction: **NO GO** broad; **CONDITIONAL GO** narrow declared compact visible deterministic scope.
- Non-LLM mechanism discovery: **CONDITIONAL GO**.
- 80-step simulation: **NO GO** at 95% target; **CONDITIONAL GO** for validated successes (92.9%).
- Long-horizon simulation: **NO GO** general; **CONDITIONAL GO** bounded scope.
- Knowledge accumulation: **NO GO** (not implemented).
- Computational economics: **CONDITIONAL GO** workload-specific real software; **NO GO** general 3× claim.
- API V1: **NO GO**.

All qualification code, raw results, ground-truth traces, manifest, learned models, counterexamples, resource/cost measurements and reproduction commands are on `research/phase17-independent-qualification`; nothing was pushed.
