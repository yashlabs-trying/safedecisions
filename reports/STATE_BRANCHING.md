# State Branching (Chunked Copy-on-Write)

## Structure (`src/state.rs`)

```
State {
  chunks: Vec<Arc<Vec<Value>>>,   // chunk size 64 by default
  n: usize,
  chunk_size: usize,
  hash: u64,                       // maintained incrementally
}
```

* `fork()`/`snapshot()` clone the vector of `Arc`s — **O(number_of_chunks)**, not
  O(values), and no value is copied.
* `set(i, v)` locates the chunk and uses `Arc::make_mut`; the chunk is copied **only
  if it is shared**. Updating an unshared chunk is in place.
* The hash is an XOR of `splitmix64(slot_index, value_key)` terms. `set` updates it
  in O(1) by XORing out the old term and XORing in the new one. An unchanged write
  is a no-op.
* Equality (`same`) first compares length and hash, then compares all values
  bit-exactly, so hash collisions cannot produce false equivalence.

## Operations and ownership

| Operation | Implementation | Cost | Notes |
|---|---|---|---|
| `snapshot` | `State::clone` | O(chunks) | immutable snapshot |
| `fork` | `State::clone` | O(chunks) | same as snapshot |
| `apply` | executor returns a **new** `State` | transition cost | parent never mutated |
| `rollback` | drop the child `State` | O(1) refcounts | shared chunks survive |
| `restore` | clone a saved snapshot | O(chunks) | |
| `commit` | replace the caller's current handle | O(1) | |
| `state_hash` | read `hash` | O(1) | |
| `release` | `Drop` | O(1) amortized | `Arc` frees last owner |

Because `State` is immutable from the API's perspective, a parent and any number of
siblings coexist without contamination. There is no undo log and no mutable overlay:
correctness is by value semantics, not by bookkeeping.

## Exact state identity

Two states are equal only if every slot is bit-identical (`identical`), after
comparing length and hash. Logical time, remaining resources, and any modeled
history are ordinary state slots, so they participate automatically. RNG state does
not exist in this deterministic milestone; when stochasticity is added, generator
state must become part of `State` before dedup can be sound.

Visited/transposition structures (`search.rs`, `verify.rs`) store
`HashMap<hash, Vec<State>>` and confirm with `same`, so a hash collision degrades
performance, never correctness. Tables are bounded indirectly by the search
expansion budget; an explicit memory cap is not implemented.

## Measured results

From `reports/raw_bench.json` (WSL2, release):

| Entities | Fork | Full copy | Speedup vs copy | Branch memory reduction |
|---:|---:|---:|---:|---:|
| 100 | 0.08 µs | 0.11 µs | ~1.4× | 78.5% |
| 1,000 | 0.87 µs | 1.92 µs | ~2.2× | 97.7% |
| 10,000 | 6.66 µs | 18.4 µs | ~2.8× | 99.6% |

Memory reduction is computed on 512 branches that each write one slot:
`unique_heap_bytes` sums distinct chunk allocations reachable from all branches and
is compared to `logical_bytes × branches`. At 10k entities, nearly all chunks are
shared and only mutated chunks are duplicated.

## Tests (`tests/cow.rs`)

* parent unchanged after child writes,
* sibling isolation,
* deeply nested branches (root → mid → leaf),
* hash round-trip and restoration,
* exact difference detection,
* real sharing under 1,000 branches (unique bytes < 50% of naive).

## Adversarial considerations

* **Cross-branch mutation** is prevented by the type system: `State::set` requires
  `&mut self`; a fork is an independent value. A child cannot reach a parent.
* **Hash collision** is handled by exact equality before dedup.
* **Refcount correctness** is delegated to `Arc`; the tests create/drop thousands of
  branches and 1,000-branch sharing without leaks (no sanitizer run; Miri not used).
* **Concurrent branch execution** was not tested. `State` contains only `Arc` and
  integers and is safely shareable, but the project does not spawn threads and makes
  no parallel scaling claim.
* **Snapshot integrity** is value-level: restoring a snapshot yields exactly the
  saved bytes, verified by hash+equality tests.

## Limitations

* Fork cost is O(chunks) ≈ O(n/64). For very wide states a persistent tree (e.g.
  `im::Vector`) could make fork O(1), at higher per-access cost. Not justified by
  current measurements (fork is already single-digit µs at 10k entities).
* Allocation of `Vec<Arc>` per fork means 1,000 forks of a 10k-entity state allocate
  1,000 × 157 `Arc` handles (~1.3 MB of handles). This is acceptable here but is a
  ceiling for extreme branching.
* No persistence to disk, no crash recovery. The requested `release()` semantics are
  ordinary drop semantics, not a durable store.
