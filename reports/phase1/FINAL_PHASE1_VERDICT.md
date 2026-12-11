# Final Phase 1 Verdict

## A. What was built (retained)

* Core engine optimizations:
  * reusable epoch-stamped dirty scratch (no per-transition O(n) clearing),
  * direct per-object scheduling from the changed-slot list,
  * exact incremental integer-sum/count aggregates (global target, local bound body),
  * adaptive full recomputation when >25% of slots change,
  * a correctness fix for unary constant folding (`-1`, `!x`),
  * an in-process `benchspec` CLI and an adaptive/direct ablation command.
* Two optional, native-validated real-world domains:
  * SQLite subset importer/validator + 40 executable tasks,
  * Git two-worktree model + 40 executable tasks.
* A fidelity loop: predict with the engine, execute in SQLite/Git, compare projections,
  record discrepancies.
* 36 tests, 900k differential transitions, 80 real tasks, raw JSON evidence, and 18
  Phase 1 reports.
* No new core dependency, no LLM, no service, no database in the engine.

## B. What research was learned

* **Batfish**: normalised IR + deterministic import + differential change analysis is
  the right pattern; adopted as subset importers + native projection diff, not code.
* **WorldCoder**: executable model + BFS/MCTS is sound; adopted the executable IR and
  search, rejected LLM code synthesis.
* **Cedar/cedar-spec**: schema/assumption validation and differential testing matter;
  adopted conservative checks/UNKNOWN, rejected a policy engine integration.
* **SAM Learning**: conservatism is essential, but a PDDL trajectory learner is not
  the right tool when an authoritative schema exists; our learner experiment was
  dominated by deterministic extraction.
* **Agent2World**: model construction/testing needs evidence, not one-shot generation;
  LLM synthesis deferred (no local large-model budget, no demonstrated need).
* **FoundationDB/Sieve/Vidur/CEGAR**: deferred; deterministic replay, fault injection,
  performance calibration, and refinement are Phase 2+ concerns.

## C. What improved computationally

| Metric | Baseline | Phase 1 |
|---|---:|---:|
| Sparse 10k/1 latency | 65.8 µs (A/B) | **8.9 µs (7.4×)** |
| Sparse 10k/1 throughput | ~15k/s | **98k–112k/s** |
| Sparse 1k/1 | 8.6 µs | 1.5 µs (5.8×) |
| Integer aggregate 10k/1 | 1,583 TPS | **111,021 TPS (70×)** |
| Integer aggregate 10k/100 | 1,438 TPS | 19,727 TPS (13.7×) |
| Dense n=100/100 | 23.5 µs | 22.4 µs (1.05×; focused 16.9, 1.21×) |
| Fork latency | 0.08–8.6 µs | unchanged |
| Core memory (tasks CLI) | 4,016 KB | 4,176 KB (+4.0%) |
| Binary | 1,448,024 B | 1,505,192 B (+3.9%) |

Causes: direct scheduling (5×), scratch reuse (~1.5×), exact aggregate deltas (up to
70×), adaptive dense path (~1.2×), and a correctness fix.

## D. What became slower

* Dense mutation is still **0.87× the reference** at n=100/100 (16.9 vs 14.7 µs); the
  ~1× target was not met.
* One dense global-real case (n=100, batch=100) measured ~5% slower than baseline in a
  50-rep focused run; within snapshot budget, slightly over the 3% transition budget.
* The SQLite **model step is slower than a native action** (17.6 vs 6.2 µs) because
  relational invariants are unindexed. This is not hidden: it is the main negative
  result.
* Full benchmark peak RSS rose ~20%, but from the added 50k-slot benchmark workload and
  branch test, not the transition path (core CLI memory +4%).

## E. Supported real-world environments

* **SQLite**: the documented schema pattern (integer PKs, one FK, CHECK, finite text
  enum), insert/delete/update, FK enforcement ON, no triggers/NULL-text/arbitrary SQL.
  Unsupported triggers → `UNKNOWN`.
* **Git**: two branch worktrees, three text files, modify/revert/commit/merge,
  protected-file policy, clean/no-conflict merge preconditions. No rebase, concurrency,
  binary files, or code correctness.
* Slot allocation and protected-file policy are explicit adapter contracts; native
  DB/Git constraints are still enforced independently.

## F. Does the simulator predict reality?

Within the declared subset: **yes**.
* SQLite: **1,575/1,575** success and **224/224** state projections (held-out
  630/630, 91/91); 225 trigger transitions correctly `UNKNOWN`.
* Git: **1,080/1,080** success and **880/880** state projections (held-out 432/432,
  352/352).
* Multi-state SQLite dataset: **280/280** success, **65/65** state.
* Total: **2,935/2,935** compared transitions, **1,169/1,169** state projections,
  **0 false SAFE**.
* Discrepancies found and fixed: unary fold (core), SQLite slot contract, Git no-op
  merge, Git harness goal.
* Remaining assumption failures: FK enforcement disabled, stale observation. These
  require environment validation/receipts (Phase 2).

## G. Does action learning help?

**No, not here.** Deterministic importer: 100% success and state accuracy, 100%
coverage. Simple differencing: 91.4% success accuracy with **12 false successes**.
Conservative exact memorisation: 0% coverage. Decision: **DEFER/REMOVE from product**;
no learned model is retained.

## H. Does the product save computation?

* **Git: yes.** Model step 0.55 µs vs commit 20.5 ms / merge 54.9 ms; compile 0.36 ms.
  Avoiding one commit/merge pays for construction hundreds of times.
* **SQLite: no, not CPU.** Model 17.6 µs vs native 6.2 µs; compile 1.87 ms. Its value
  is safe multi-step planning (BFS 25 vs greedy 20) and verification, not speed.
* Validation uses 35 SQLite and 60 Git native executions for 25/35 accepted plans.
  Zero-token simulation is **not** zero total cost.

## I. Does the engine improve decision outcomes?

* SQLite: BFS + verification reaches 25/40 tasks; one-step greedy 20/40; 10 no-plan
  cases proven impossible; 5 trigger cases UNKNOWN.
* Git: BFS reaches 35/40; greedy 10/40; 5 protected-policy tasks proven no-plan.
* No false SAFE; every accepted plan was replayed natively and reached its goal.
* It is **inferior to direct SQLite dry-runs** for single-step DB validation.
* It is **superior** where multi-step consequences and expensive actions matter (Git).

## J. Complexity added

* Rust: +861 lines (+14.9%), binary +3.9%, **0 new dependencies**, no new production
  module, +3 tests (36 total).
* Optional Python validation: ~2.1k lines (importers, task suites, measurements). This
  is the dominant maintenance surface; it is not linked into the engine.
* No plugin/framework/service/database/graph-DB was added.

## K. What was removed/rejected

* Action-model learner (no retained model; script is evidence only).
* LLM-assisted compiler (BLOCKED/DEFER).
* Multi-axis relational IR (encoding suffices; not the bottleneck).
* Parallel search (not a measured bottleneck).
* FoundationDB/Sieve/Vidur integrations and CEGAR (out of scope/deferred).
* No rejected experiment remains on the hot path.

## L. What stops it from being substantially better

1. Unindexed relational invariants (SQLite model slower than native).
2. O(n) real/min/max aggregates.
3. Narrow, hand-shaped importers; no general schema/config normalization.
4. No assumption validation, drift detection, or receipts.
5. Single-axis encoding and O(n²) uniqueness at scale.
6. Single-threaded search (not yet material).
7. Limited Git/SQLite semantic coverage.

## M. Phase 2 (recommended, not started)

1. Indexed relational invariants/aggregates (evidence: 17.6 vs 6.2 µs).
2. Assumption validation + state receipts + drift (evidence: FK-off/stale divergence).
3. Generalize importers with a supported-feature table and native tests.
4. Discrepancy-driven refinement (CEGAR-lite) with human/native approval.
5. Real-agent study on Git tasks where the economics are positive.
6. Parallel root search only if search latency becomes material.
Each has explicit evaluation and removal criteria in `PHASE2_RECOMMENDATIONS.md`.

## Gates and readiness

| Subsystem | Status | Score |
|---|---|---:|
| Core computational engine | **GO** | 7/10 |
| Performance | **CONDITIONAL GO** (sparse/aggregate strong; dense 0.87× ref) | 7/10 |
| World-model construction | **CONDITIONAL GO** (two narrow subsets) | 5/10 |
| Action-model discovery | **NO GO / DEFER** | 2/10 |
| Real-world fidelity | **CONDITIONAL GO** (100% within declared scope) | 6/10 |
| Decision usefulness | **CONDITIONAL GO** (Git positive; SQLite CPU-negative) | 6/10 |
| Safety verification | **GO within model** (0 false SAFE; UNKNOWN policy) | 7/10 |
| Maintainability | **CONDITIONAL GO** (core clean; Python harness large) | 6/10 |
| Production readiness | **NO GO** (no drift/receipts/general importers) | 3/10 |

## Is SafeDecisions substantially more useful than its previous version, relative to the complexity and cost introduced?

**Yes, conditionally.** It now predicts and verifies real SQLite and Git operations
with 100% observed fidelity on a declared subset, finds multi-step plans that greedy
strategies miss, and blocks unsafe plans, at zero LLM tokens. Core complexity rose
~15% with no new dependency. However, it is **not** a CPU saver for fast SQLite, it
does not cover arbitrary schemas/repos, and it lacks drift/receipts. The value is real
for expensive-action, multi-step, safety-sensitive decisions; it is not yet a
production decision system.

**Phase 1 stops here.** No Phase 2 work was started. No external push was performed;
the validated milestone is committed locally on `phase1/real-world-intelligence`.
