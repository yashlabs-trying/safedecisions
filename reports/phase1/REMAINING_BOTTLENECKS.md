# Remaining Bottlenecks (Ranked)

1. **SQLite invariants are more expensive than native actions.**
   Model step 17.6 µs vs native action 6.2 µs because uniqueness/FK are O(n²)/O(n)
   predicates evaluated every transition. *Impact:* the model is not a CPU saver for
   fast local DBs. *Fix:* indexed/derived counters for uniqueness and FK counts, or
   incremental relational invariants. *Evidence:* `benchspec_sqlite.json`,
   `cost_native.json`.

2. **Global real/min/max aggregates remain O(n).**
   Int sum/count are incremental (111k TPS @10k), but real sums still run at ~3.3k TPS
   and cap mixed workloads. *Fix:* exact integer aggregates are done; floating point
   needs a numerical policy (compensated sums or reference fallback). *Evidence:*
   `final_bench.json` global suite.

3. **World-model construction is narrow and hand-shaped.**
   SQLite supports one validated schema pattern; Git supports two worktrees/three
   files. Importers are ~1k Python lines and do not parse arbitrary DDL/configs.
   *Impact:* no broad real-world coverage. *Fix:* schema-driven importer with explicit
   supported-feature matrix and UNKNOWN for the rest.

4. **No assumption validation, drift detection, or receipts.**
   Disabling FK enforcement or mutating state behind the model causes divergence
   (`adversarial_world.json`). *Impact:* unsafe production use even with a correct
   model. *Fix:* observe/validate environment assumptions, state digests, freshness,
   receipt invalidation.

5. **Action-model learning is not useful here (and unsafe if naive).**
   Deterministic importer 100% vs differencing 91.4% with false successes; exact
   memorisation 0% coverage. *Impact:* no reason to carry a learner. *Fix:* revisit
   only for no-schema domains with conservative guards.

6. **Dense changes still below reference speed.**
   0.87× reference at n=100/100 (16.9 vs 14.7 µs). *Impact:* modest. *Fix:* avoid
   dirty marking/statistics in the full path or a dedicated dense kernel.

7. **One-axis relational encoding.**
   Works for the two domains but uniqueness is O(n²). *Impact:* scaling limit.
   *Fix:* explicit sparse relation entities/indexes only if a real domain demands it.

8. **Single-threaded search/verification.**
   Not a bottleneck for these tiny tasks (≤34 states expanded) but limits larger
   lookahead. *Fix:* deterministic root-level parallelism after evidence.

9. **Git model scope.**
   No rebase/cherry-pick/concurrency/binary files; protected-file policy is an adapter
   contract. *Impact:* narrow applicability.

10. **Validation harness process overhead.**
    CLI subprocess calls dominate the Python evaluation, not engine runtime. In-process
    `benchspec` was added for honest engine timing. *Impact:* measurement only.
