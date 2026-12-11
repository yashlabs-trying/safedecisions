# Differential Testing

## Purpose

The optimized incremental executor must produce exactly the same transition as the
simple full-recomputation reference executor. The reference is intentionally written
as a separate code path: it keeps a contiguous `Vec<Value>`, evaluates **every** rule
on **every** object, and does no dirty tracking. The incremental executor uses the
chunked COW `State`, dirty bitsets, and trigger tests.

## Method (`tests/differential.rs`)

For each transition:

1. Build a random action from the set whose preconditions/permissions hold.
2. Step the reference on `Vec<Value>`.
3. Step the incremental executor on `State`.
4. Compare:
   * full next-state vector (bit-exact through `Value`),
   * reward (`to_bits`),
   * `terminated`,
   * all `(invariant, holds)` pairs,
   * changed-slot **count** (reference reports the exact set; incremental exposes
     the count of dirty slots),
   * incremental hash vs a hash freshly built from the reference result,
   * `State::same` (exact values) on the reference result.

Random generator: deterministic xorshift64 with per-test seeds; action choice and
parameters are seeded.

## Coverage and budget

| Test | Domain | Transitions |
|---|---|---:|
| `differential_inference_small` | `examples/inference_scaling.json` (2 entities, aggregates) | 20,000 |
| `differential_synthetic_sparse` | 32 entities, per-object rules, concrete/live deps | 30,000 |
| `differential_synthetic_wide` | 200 entities | 20,000 |
| `differential_multiple_seeds` | 16 entities, seeds 1,7,99,12345,987654321 | 5 × 6,000 = 30,000 |
| **Total** | | **100,000** |

`differential_budget_is_at_least_100k` asserts the planned budget.

The synthetic spec exercises:
* a `foreach` derived rule (`headroom`) with per-object bound dependencies,
* bound-checked mutable ints (`slots`, max 64) and real `load`,
* a `forall` invariant over the derived variable,
* a global aggregate reward,
* two action schemas, one with a real-parameter discrete domain.

## Result

```
differential_inference_small ... ok
differential_synthetic_sparse ... ok
differential_synthetic_wide ... ok
differential_multiple_seeds ... ok
test result: ok. 5 passed; 0 failed
```

100,000 randomized transitions, zero mismatches. The suite completes in ~1.5–2.3 s
in release in WSL2.

Reproduce:

```bash
cargo test --release --test differential -- --nocapture
```

## Bugs this caught during development

* A random walk exceeded a declared `slots` max (64) and produced a bound error;
  the test was corrected to add a precondition, which also validated that bounds are
  enforced rather than silently clamped.
* The changed-slot count comparison ensures the incremental dirty set does not
  over/under-report for per-object rules.

## What is not covered

* Stochastic transitions (not implemented).
* Multi-axis relational variables (not implemented).
* Concurrency/thread interleavings (no threads).
* Fuzzing of the JSON parser against arbitrary bytes; the parser has depth/token
  limits and malformed-input tests, but no coverage-guided fuzzer was run.
* Long-chain dependency graphs beyond the multi-rule examples; the topological and
  dependency logic is unit-tested indirectly but a dedicated large-DAG differential
  test would strengthen confidence.
