# Removed duplication

Compare `git diff df1457f -- src`. All source paths refer to the audited tree.

* src/verify.rs:109–130 reuses plan verification for a single action. The separate
  implementation and the repeated applicability call were removed. The executor
  already enforces permission and preconditions. Rejected actions still carry a trace.
* src/exec.rs:35–65 centralizes the two identical guard and enumeration routines
  over ReadSlot. Rule propagation stays independent between the two executors.
* src/state.rs:36–63 removes an intermediate whole-vector copy when building
  chunks from a slice. src/search.rs:300–440 stores arena indices in cost buckets
  instead of additional state forks. A no-op stale-entry test was removed.
* src/assign.rs:134–258 replaces two recursive traversals with bounded explicit
  worklists and reuses the empty PlanResult constructor. It removes duplicate
  result structures and avoids stack depth tied to input graph depth.
* src/compile.rs:781–792 removes a vector of label matches and repeated prefix
  formatting. The first two matches are sufficient to detect ambiguity. Redundant
  enum retention and a default construction whose result was unused were removed.
* src/search.rs:565–729 returns the first full goal witness from Monte Carlo search.
  The earlier best-node record discarded the simulated suffix. Reward optimization
  is not promised by this heuristic route.

Net physical source change is 7,002 to 6,932 lines including in-module tests and
CLI benchmark code. This is not a count of dead code. No production module was
shown unreachable. Test and audit harnesses grew. The unchanged public declaration
count does not imply source compatibility for callers using struct literals.
The IR now explicitly models category and schema_version metadata.
