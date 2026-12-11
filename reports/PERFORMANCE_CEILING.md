# Performance Ceiling

## Cost models

Full recomputation (reference):

```
T_ref ≈ E_effects + Σ_all_rules C_rule + C_reward + C_invariants
```

Incremental:

```
T_inc ≈ E_effects + O(slots + vars)            # dirty bitmap allocation
      + Σ_affected (trigger + C_rule)
      + C_reward + C_invariants
      + O(changed/CHUNK)                        # COW chunk copies
```

With a global aggregate/reward/invariant:

```
C_reward = O(n)  or  C_invariant = O(n)   ⇒  T_inc ≥ O(n)
```

Branching:

```
M_full  = branches × state_size
M_cow   = base_state + Σ(branch_unique_chunks) + Σ(branch_chunk_handles)
```

## Measured ceilings (i5-1155G7, WSL2, release)

| Workload | Measured | Limiter |
|---|---:|---|
| 100 entities, 1 changed, local | ~1.07M transitions/s | fixed overhead / small state |
| 1,000 entities, 1 changed, local | ~78k/s | dirty bitmaps, trigger scans |
| 10,000 entities, 1 changed, local | **19.3k/s** | dirty bitmaps + chunk handles |
| 10,000 entities, 1 changed, global | ~2.0k/s | O(n) aggregate + O(n) reward |
| 10,000 entities, 100 changed, local | ~13.6k/s | affected work + fixed overhead |
| 100 entities, 100 changed, local | ~43k/s (0.64× ref) | incremental overhead > full recompute |

Why 100,000 transitions/s is not reached at 10k entities:

1. Per-transition **O(slots) dirty-bitmap allocation** (~10 KB zeroed + allocation
   at 10k). Reusable epoch-stamped buffers would remove it.
2. **O(rules × n) trigger scanning** for `foreach` rules; each rule scans its object
   range to test dirty bits. A dirty-slot → rule index would make this O(changed).
3. **Global reward/aggregate** in the global suite is irreducibly O(n) unless an
   incremental aggregate is maintained.
4. **Fork cost O(chunks)** and allocation of `Vec<Arc>` per state (~157 handles at
   10k), which search/branching multiplies.

Why 1,000,000 transitions/s is not reached at large n:

* Each state is `8 bytes × slots`; touching even 1% of 1M slots is ~80 KB per step,
  i.e. memory bandwidth and cache misses dominate.
* Dirty bitmaps of 1M bytes and chunk-index clones dominate the transition.
* State hashing is O(1) per write but writes hit cache-unfriendly chunks.
* Search multiplies state count; dedup tables become memory-bound.

## Compilation vs execution

Compile is tens of microseconds to a few milliseconds for the measured models; it is
amortized after a handful of steps. Compilation cost is not a ceiling for simulation
or search at these sizes. No JIT/LLVM is used; measurements did not justify it.

## Verification cost

* Single action/plan checks are O(steps) with O(1) per transition plus O(n) aggregate
  expressions.
* Lookahead/reachability are bounded by expansions and are the practical bottleneck
  for safety analysis, not transition cost. State dedup memory grows with unique
  reachable states.
* In the 100-task suite the largest BFS used 73 unique states, so verification was
  cheap; adversarial/deep horizons can blow up exponentially (PSPACE-hard planning).

## Theoretical vs measured

| Prediction | Observation |
|---|---|
| Sparse incremental cost ∝ affected subgraph | Confirmed (14.1× at 10k/1) |
| Global aggregate makes cost O(n) | Confirmed (~2.2× regardless of mutation) |
| COW fork ∝ chunks, memory ∝ unique chunks | Confirmed (µs forks, 99.6% saving) |
| Incremental loses when everything changes | Confirmed (0.64× at 100/100) |

The measurements match the cost model qualitatively and in order of magnitude. They
do not support a claim of 1M transitions/s on large graphs.
