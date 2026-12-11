# Incremental Causal Execution

## Idea

After an action changes a small set of slots, only rules whose dependencies were
changed can produce a different value. `IncrementalExecutor` recomputes those rules
(and only the affected objects of `foreach` rules), in topological order, and stops
propagating when a rule's output is unchanged.

## Dependency extraction (compile time)

`collect_deps` walks each compiled rule expression and records three kinds of
dependencies:

| Kind | Source | Precision |
|---|---|---|
| `dep_vars` | whole-variable reference (aggregation, other-bind reference) | any slot of the variable |
| `dep_slots` | concrete reference `x(obj)` / `x(0)` | that slot only |
| `dep_bound` | `x(?x)` where `?x` is the **rule's own** foreach binding | slot `base + object` |

Variable references inside an aggregation become `dep_vars` (conservative: all
slots). Dynamic indexing is rejected, so every dependency is statically known.
`dep_vars ∪ dep_slots→var` drives topological ordering; concrete slot edges are
resolved to their producing rule through `slot_var`.

## Runtime algorithm

```
next = state.fork()
dirty_slot[slots] = false; dirty_var[vars] = false

for each effect: evaluate RHS on the PRE-state, write next[slot]
   if value changed: dirty_slot[slot]=true; dirty_var[var]=true

for rule in topological order:
   if rule.foreach_bind is None:
       if triggered(rule): evaluate once; if changed: mark target dirty
   else:
       for obj in 0..n:
           if triggered(rule, obj): evaluate slot base+obj; if changed: mark dirty
```

`triggered` returns true if any `dep_vars` variable is dirty, any `dep_slots` slot
is dirty, or any `dep_bound` slot `base+obj` is dirty for the current object.

Because rules are visited in topological order, when a rule is considered all of
its producers have already had the chance to mark their targets dirty. A rule is
therefore evaluated after the final value of every dependency is known.

## Correctness argument

Let `R` be the reference full-recompute result and `I` the incremental result.
Proceed by induction over the topological order.

* Effects are applied identically and all their changed slots are marked dirty.
* For a rule `r` at position `k`, assume all earlier rules' target slots in `I`
  equal those in `R`. If `r` is triggered, its dependencies differ from their
  pre-step values, so it may differ and is recomputed; if it is not triggered,
  every dependency slot equals its pre-step value and (by induction) equals the
  reference input, so `R`'s value for `r` is unchanged and leaving `I` at its
  pre-step value is correct.
* If a recomputed value equals the old value, consumers need not be triggered,
  which is sound because their inputs are unchanged.
* Self-reference reads the pre-step value because the target slot is written only
  after its own evaluation; aggregation over the target is rejected at compile time.

This is validated empirically by 100,000+ differential transitions
(`DIFFERENTIAL_TESTING.md`), including multi-rule chains, per-object rules, and
concrete-slot dependencies.

## Soundness fallback

The implementation never skips a potentially relevant rule: dependency coverage is
static and conservative; anything unknown (dynamic index, aggregate self-reference)
is rejected. There is no heuristic "probably unaffected" shortcut.

## Cost model

```
T_incremental ≈ effect evaluation
              + Σ_{affected rules} (trigger test + rule evaluation)
              + dirty-bitmap allocation
```

The dirty bitmaps are `Vec<bool>` of length `slots` and `vars`, allocated per
transition. At 10k entities this is a measurable fixed cost (~tens of µs) and is the
main reason throughput saturates around 19k/s for that size.

## When incremental stops winning (measured)

`reports/raw_bench.json` (local, no global aggregate):

| Entities | Changed | Speedup |
|---:|---:|---:|
| 100 | 1 | 9.2× |
| 100 | 10 | 2.8× |
| 100 | 100 | **0.64×** |
| 10,000 | 1 | 14.1× |
| 10,000 | 100 | 10.4× |

Two independent causes:
1. **Fraction of state affected.** When most slots change, the reference's "wasted"
   work disappears and the dirty machinery becomes pure overhead.
2. **Global coupling.** A global aggregate rule, global reward, or `forall` invariant
   is O(n) every step; incremental throughput then converges to the aggregate cost
   (~2.2× measured, see `ABLATION_RESULTS.md`).

## Future work justified by the measurements

* Incrementally maintained aggregates (sum/count/min/max) with inverse operations
  where exact, and recomputation otherwise.
* A dirty-slot → rule index to avoid scanning all objects of every `foreach` rule.
* Reusable per-thread scratch buffers for dirty bitmaps and binding environments.
* Adaptive fallback: if the dirty fraction exceeds a threshold, run the reference
  path (the reference is already available and would be faster at 100%).
