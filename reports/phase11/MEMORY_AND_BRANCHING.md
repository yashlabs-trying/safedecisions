# Memory and shared state

The final State is an Arc-owned directory of Arc-owned value chunks. It adds one shared allocation to a newly private directory. State::fork, Session::reset and branch discard normally change a reference count. The last owner pays for freeing the directory and chunks. The first write still copies directory pointers and at most one chunk per touched chunk. There is no linked history to compact. An unchanged value avoids copying. Replaying from a parent does not mutate that parent.

## Isolated results

| Work | Phase 10 | Phase 11 |
|---|---:|---:|
| 100k entities, two arrays, median snapshot and drop |6262 ns|60 ns|
| Same layout, median contiguous copy |209583 ns|340367 ns|
| Snapshot plus one write |6615 ns|7353 ns|
| Read-only snapshot heap allocation |3128 B|0 B|
| Private bytes per one-write branch |11360 B|11400 B|
| 10,000 changed children, extra live payload and directories |113.60 MB|114.00 MB|
| Profile peak RSS |151824 KiB|152264 KiB|
| One million scalar slots, read-only snapshot |27644 ns|41 ns|
| One million scalar slots, snapshot plus one write |29809 ns|34298 ns|

At 100k the read-only fork is about 104× faster than Phase 10. On the final build a changed branch uses 281× less private heap than a 3.2 MB contiguous copy, and took about 46× less time than full copying alone. This comparison is against materialization. The previous engine was already efficient at changed branches. Extra heap grew by 40 bytes per private directory relative to Phase 10 and first-write latency regressed. The one-million test measures State operations only.

The instrumented system allocator measured net live allocations after reserving the frontier vector. It excludes that common handle storage, stack, allocator overhead and shared base. All widths (100, 1,000 and 10,000) at all five sizes returned exactly to the pre-fill live allocation count after clearing. These are raw State forks. Session still caps concurrent live handles at 256. The 1,000-step local trace and the nested snapshot rollback test cover deep use. The 10k-wide frontier was measured, not extrapolated to a million branches.

Variant E replaced Arc<Vec<Value>> chunks with Arc<[Value]>. It removed a heap allocation per detached chunk but enlarged the pointer table. At 100k it took 14,464 bytes per changed branch and at a million slots it requested 39,472 bytes per write versus 23,864 in A. E is retained only as a disposable experiment. No arenas, overlay chains, string tables or duplicate state format. See raw/{A,F}/isolated/profile.jsonl and profile.time, and raw/E/profile.jsonl.
