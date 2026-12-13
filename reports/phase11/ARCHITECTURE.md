# Verified simulation sessions

The immutable Program owns the compiled rules, slot map and topological order. Each Session context borrows one Program, its own executor scratch, a finite work allowance, cancellation flag and deadline. Independent simulations can share a Program across threads. Within a worker, forks share one single-threaded context. There is no global cache or daemon.

1. Session::new checks the complete initial state and rejects incomplete models. It builds one Scope per invariant with the same dependency walker used for rule compilation.
2. State::fork now shares an immutable directory of reference-counted chunks. First change detaches the pointer directory if needed and then the changed chunk. No linked overlay or flattening threshold. State::same accepts pointer identity, otherwise compares exact scalar representations after shape and hash checks. Differently chunked states retain a slot-by-slot comparison.
3. Session::step checks terminal state and charges work before lookup. Optional replay stores one successful input, action, successor and prediction. A miss enters the existing executor. Effects read the same parent. Per-slot and per-variable generation stamps plus the changed-slot list include every changed derived result. Wrap clears stamps. These transient versions never identify states across siblings.
4. Only the private verified-parent entry point uses incremental checks. An accepted parent implies every invariant held. Scope::check uses the following rules.

| Constraint dependency | Verification |
|---|---|
| Local scalar or fixed connected slots | Reuse true when all referenced slots stayed clean. Otherwise evaluate the expression. |
| Pointwise outer forall | Gather dirty object indices from all bound bases, sort and deduplicate. Evaluate in increasing order to preserve short-circuit errors. |
| Fixed relationship or shared threshold in forall | A changed fixed input forces full evaluation. |
| Nested aggregate, exists or global input | Track all referenced variables conservatively. Recompute the expression when any relevant input changes. |
| High mutation count | Recompute the entire quantifier when changed slots reach half the bound cardinality. |
| Arbitrary externally supplied state | The public executor and independent reference both evaluate all invariants. |
| Unsupported or unmodeled transition | Decline admission. No cached authority. |

5. Every omitted term previously evaluated to true and all of its inputs are identical. The expression walker considers both branches of a conditional. A changed data-dependent selector therefore invalidates its dependent check. Topological rule propagation covers indirect changes. Existing proven integer/count deltas remain, with ordered recomputation for unsupported reductions. Cyclic derived rules remain rejected.
6. Invariants, goals and deadlines are checked before committing. Retain the parent for rollback, drop the child to discard or move the child into the selected session to commit. Reset restores the checked root. Observe borrows a State. Materialize with to_vec only at a boundary.

Static entity indices cannot be deleted, renumbered or inserted during a session. Presence can be modeled as a Boolean or 0/1 state variable. A topology, policy, domain, external observation model or schema change needs a newly compiled program and fresh context. No foreign snapshots can be injected. Unfamiliar environments, stochastic effects, dynamic schema discovery and live external execution are outside this design.

## Why no additional graph or memo tables

The profile isolated expensive scans inside quantifiers. Sparse base lists reuse existing metadata without an edge per object. They still scan the invariant list and the dirty frontier. A graph-wide reverse index or bitset would require additional construction, storage and invalidation. Neither is justified by this suite. Fixed-length copy-on-write paths bound lookup depth independent of history. The existing search keeps cost/depth dominance and exact equality within a bounded search call. It shares no suffix results across objectives or policies. Reward histories remain the responsibility of the separate rollout algorithm.
