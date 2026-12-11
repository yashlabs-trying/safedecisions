# Final Engineering Verdict

This verdict is evidence-based. Raw data: `reports/raw_upstream/`,
`reports/raw_bench.json`, `reports/raw_task_results.json`,
`reports/raw_agent_eval.json`. Hardware: i5-1155G7 (4C/8T), 16 GB, WSL2 Ubuntu,
Rust 1.100.1 release.

## The 28 answers

1. **What did we build?** A Rust engine that compiles a versioned typed JSON Graph
   IR into grounded actions and a topologically ordered rule program, with a
   reference full-recompute executor, an incremental causal executor, chunked
   copy-on-write state, integrated BFS/UCS/A*/beam/MCTS, pre-flight
   SAFE/UNSAFE/UNKNOWN verification with counterexamples, a CLI, 33 tests, 100
   generated tasks, and a local real-model evaluation.

2. **Which upstream limitations were independently verified?**
   Full CPF recomputation per step; string-tag expression dispatch; dense relational
   arrays; no copy-on-write/branch API; planners outside the simulator; no integrated
   verdict API; vectorized `if` evaluating both arms for mixed predicates (closure of
   #238 is partial); server seed handling partially addressed (#273);
   interval/constraint integration still open (#244); literal constraint bounds open
   (#241).

3. **Which did we eliminate?**
   For supported deterministic models: per-step full recomputation on sparse change
   (incremental executor), whole-state copies for branching (chunked COW), the need
   for an external planner for small finite problems (integrated search), and the
   absence of a pre-execution verdict (SAFE/UNSAFE/UNKNOWN + counterexamples).

4. **Actual transition throughput?**
   19,348 transitions/s at 10,000 entities with 1 changed (local); 1,073,511/s at 100
   entities; 1,963/s at 10,000 entities with a global aggregate. Upstream (numpy,
   this host): 6,269/s (SysAdmin), 2,370/s (Wildfire), 655/s (Traffic).

5. **How much faster on equivalent workloads?**
   Versus **our own reference** full-recompute executor: **6.7–14.1×** on sparse
   workloads, 0.64× at 100% mutation. Versus upstream: **not established**; no
   semantically equivalent domain was built, so no cross-engine speedup is claimed.

6. **How much memory does branching save?**
   78.5% at 100 entities, 97.7% at 1,000, **99.6%** at 10,000 (512 one-write branches).

7. **How does performance scale with graph size?**
   Reference is O(n). Incremental local change is roughly O(affected) plus per-step
   O(n) overhead (dirty bitmaps, trigger scans, chunk handles), so measured speedup
   grows with n: 9.2× (100), 6.7× (1k), 14.1× (10k). Throughput at 10k is 19.3k/s.

8. **How does it scale with affected-state size?**
   0.01% affected → 14.1×; 1% → 10.4×; 10% (n=100) → 2.8×; 100% → **0.64×** (slower
   than full recompute). The crossover is measured, not hidden.

9. **Which optimization contributes most?** Incremental dependency-aware execution,
   then chunked COW branching.

10. **Which optimization failed?** None failed outright. Incremental execution is a
    net loss beyond the measured crossover; MCTS is weak on sparse goals; global
    aggregate handling remains O(n) and caps the speedup at ~2.2×.

11. **How many local tasks were completed?** 100 generated (20 per category);
    88 planned and independently verified; 12 exhaustively no-plan.

12. **How many tasks involved real executable systems?** **0 of the 100.** They are
    modeled in the Graph IR. (Upstream benchmark reproduction did execute the real
    pyRDDLGym on three real RDDL domains, which is reported separately.)

13. **How many involved real AI agents?** **30 tasks** with a real local model,
    Qwen2.5-0.5B-Instruct on CPU (no API).

14. **Did agents make better decisions?** The deterministic planner did: **27/30**
    vs unassisted model 13/30, precondition model 7/30, one-step-simulation model
    15/30. The model itself did not beat the planner.

15. **Did agents consume fewer model tokens?** The planner consumed **0** tokens
    (27/30). Model conditions consumed 6.9k/7.0k/21.3k input tokens and
    0.95k/0.77k/1.03k output tokens for 13/7/15 successes. One-step simulation used
    3.1× the input tokens of unassisted for a modest gain.

16. **Did the engine prevent unsafe modeled decisions?** Yes: 9 unassisted model
    plans violated an invariant while the planner produced a verified safe plan on
    the same task; `check_plan`/lookahead blocks any plan it is given from executing.

17. **Any false SAFE verdicts?** **0 observed** across tests and 100 tasks. `SAFE`
    requires a completed search/check; budget exhaustion and unmodeled elements
    return `UNKNOWN`.

18. **What is the UNKNOWN rate?** 0/100 on the supported generated tasks. UNKNOWN is
    produced deliberately for unmodeled models, evaluation errors, and exhausted
    budgets (tested), not on fully supported tasks.

19. **What percentage of the modeled domain is supported?** Not quantifiable as a
    single number. Supported: deterministic bool/int/real/enum state, one entity
    axis, derived rules with static dependencies, finite grounded actions,
    aggregates, invariants, rewards. Unsupported: stochastic/continuous transitions,
    multi-axis relational fluents, dynamic indexing, unknown values, importers.
    Because stochasticity and relational fluents are central to RDDL, the engine
    **cannot run the RDDL benchmark domains**.

20. **How accurately does it predict real-world effects?** **No evidence.** No real
    system was observed or modeled; fidelity is untested.

21. **What limits model completeness?** No importers (K8s/OpenAPI/Terraform/SQL/IAM),
    no stochasticity/continuity, single entity axis, no unknown values, no
    observation/drift loop.

22. **What prevents 100,000 transitions/s?** Per-transition O(n) dirty-bitmap
    allocation, O(rules×n) trigger scanning, global aggregates/rewards O(n), and
    O(chunks) fork/handle costs. At 10k entities the sparse rate is ~19k/s.

23. **What prevents 1,000,000 transitions/s?** Memory bandwidth and cache behavior
    for large states, 1M-bit/byte dirty structures, chunk-index cloning, global
    reductions, and search/dedup memory growth.

24. **Which problems are fundamentally hard?** General planning is PSPACE-complete;
    unbounded verification is undecidable; exact stochastic/continuous inference is
    hard; model fidelity to real systems is not solvable by the engine alone.

25. **What prevents production deployment?** No importers, no fidelity/drift, no
    execution receipts or state revalidation, no stochastic/relational support, no
    concurrency, no memory quotas, and only a 0.5B-model agent study on generated
    tasks.

26. **Which improvements next?** Incremental aggregates; reusable/epoch dirty
    buffers; dirty-slot→rule index; adaptive full-recompute fallback; deterministic
    root-parallel search; deterministic importers with provenance; fidelity/drift
    and receipts; a Gymnasium/Python RL binding with tabular qualification.

27. **Is it genuinely differentiated from pyRDDLGym and existing planners?**
    **As a general simulator, no** (pyRDDLGym is far more expressive). **As a
    compiled decision engine for a narrower deterministic model, yes**: incremental
    causal execution, chunked COW branching, integrated search, and
    SAFE/UNSAFE/UNKNOWN pre-flight verdicts are delivered together with measured
    evidence, which the upstream stack does not provide in one engine.

28. **Is the fundamental hypothesis supported by evidence?** **Yes, partially.**
    The engine makes thousands of transitions with zero LLM tokens, verifies before
    acting, and a deterministic planner/verifier decisively outperforms a small local
    model (27/30 vs 13–15/30, 9 unsafe model plans prevented). Caveats: small model,
    generated shallow tasks, no real-world fidelity, and no IID industrial benchmark.

## Qualification gates

| Gate | Status | Basis |
|---|---|---|
| A Compiler correctness | **PASS** | 8 adversarial + cycle/type/reference tests; explicit diagnostics |
| B Executor correctness | **PASS** | 100,000 differential transitions, zero mismatches |
| C Branch correctness | **PASS** (single-threaded) | fork/sibling/nested/hash/memory tests; no concurrency test |
| D Safety correctness | **PASS** (within model) | 0 false SAFE; UNKNOWN on budget/unmodeled/errors; counterexamples replay |
| E Performance | **CONDITIONAL PASS** | strong sparse/COW results; global coupling and high mutation limit it |
| F Agent usefulness | **CONDITIONAL PASS** | planner beats 0.5B model; 9 unsafe plans prevented; generated tasks only |
| G Real-world fidelity | **NO GO / BLOCKED** | no importers, observations, or drift |

## Subsystem readiness

| Subsystem | Status |
|---|---|
| Graph IR + compiler | **GO** (for the documented subset) |
| Reference executor | **GO** |
| Incremental executor | **CONDITIONAL GO** (sparse); needs adaptive fallback and aggregate handling |
| COW state + dedup | **GO** (deterministic) |
| Search | **CONDITIONAL GO** (BFS/UCS); A* heuristic unproven, MCTS weak |
| Safety verification | **CONDITIONAL GO** (sound in scope; no fidelity) |
| Importers | **NO GO** (not built) |
| RL/Gymnasium interface | **NO GO** (not built; no Q-learning qualification) |
| LLM-assisted compiler | **BLOCKED** (not built) |
| Baton adapter | **NO GO** (not built) |
| Decision trace persistence/replay file | **CONDITIONAL** (JSON outputs and test replay; no stored trace format) |
| Drift detection | **NO GO** |
| Parallel lookahead | **NO GO** |
| 100-task suite | **CONDITIONAL GO** (generated, 5 templates; not 100 authored industrial cases) |
| Real-model eval | **CONDITIONAL GO** (30 tasks, 0.5B model) |

## Readiness score

* **Production readiness: 3/10.** No fidelity, importers, receipts, stochastic or
  relational coverage, concurrency, or memory quotas. Not deployable.
* **Research/engineering foundation: 7/10.** The core loop (compile → simulate →
  explore → verify) is implemented, measured, differentially validated, adversarially
  tested, and demonstrated against a real local model. The headline hypothesis is
  supported within a clearly bounded model family.

The product is genuinely differentiated only as a **narrow deterministic decision
engine**, not as a replacement for a general RDDL simulator. The next milestone that
would most increase the score is not more micro-optimization; it is **incremental
aggregates + deterministic importers + fidelity/drift with receipts**, in that order,
because those are what separate a fast toy from a trustworthy decision system.
