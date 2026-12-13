# Gate zero and the rollout audit

## The index mismatch was real

At c721339 `collect_local_bases` stored a variable ID from slot_var[base]. `analyze_agg` interpreted the ID as another slot and the executor compared it to an absolute base. With four objects and pad preceding x, x is variable 1 at base 4. The width check accidentally examined pad. The incremental path missed the write to x(b), keeping a stale total. Full recomputation updated the total.

See raw/gate0.txt and tests/phase10.rs. The two declaration orders, two initial values, two reduction kinds and adaptive on/off produced eight mismatches in sixteen comparisons. The verifier separately uses adaptive execution, so there are four distinct false SAFE scenarios, each printed in both comparisons. At zero the reference reward was 1, the optimized result 0. At four the reference reward was 3, the optimized result 4. In both cases the actual modeled invariant failed and termination was missed. This can change successor availability, goal tests, plans and safety. Do not rely on historical certificates that used affected dependencies. The original runs remain evidence for their recorded input sets only.

Commit 938946e stores absolute bases throughout. src/compile.rs now includes per-object producers when computing rule order and levels and rejects direct, bound and aggregate self-reads. tests/phase10.rs exercises a reversed declaration chain and a mixed local/global expression. The reference executor shares compiled metadata, so the test also checks the expected initial value by hand.

## Ordered arithmetic

The ordered reduction of [i64::MAX, 1, -1, 0] must fail at its second term even though the mathematical final total fits. An old delta of one hid that failure. A large difference can also overflow when both endpoints fit. Only a simple integer slot with both finite validated bounds and twice the entity count times the maximum absolute bound within i64::MAX gets sum deltas. This bounds every prefix and partial difference. Counts are bounded by entity count. Compound, unbounded and real sums use the original ordered evaluator. No incremental floating-point, short-circuit forall/exists or extrema cache was added. The redundant aggregate type inference was removed. The guard can trade speed for exact errors.

## Counterfactual reward

raw/repeat-before.json records a complete score of three on a five-step constant reward-one loop. State identity alone cannot dominate later paths that accumulated more reward. src/verify.rs best_rollout now retains the largest accumulated reward per exact state in FIFO arrival order. An earlier arrival with no lower reward has at least as much remaining depth. Later higher rewards remain eligible and queued predecessors are retained. Errors make a comparison incomplete, nonfinite cumulative reward is rejected, and a zero continuation budget no longer silently becomes one. Complete means bounded modeled reward over prefixes with optional stopping. It is not an exact Q-value for an external environment.

UCS still compares both cost and depth. A* retains caller heuristics without proving admissibility. A witness and an optimality proof remain distinct. Beam and MCTS are budgeted heuristics. One-step or multi-step safety comes from the verifier within model scope. The environment can still disagree. See WORLD_MODEL_AND_BELIEFS.md.
