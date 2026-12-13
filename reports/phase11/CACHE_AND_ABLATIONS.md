# Cache effectiveness and ablation

Session::set_replay_cache(true) is opt-in. Each context owns at most one entry, shared across its forks. Misses execute the existing transition code. Only successful verified transitions replace the entry. A rejected action leaves the prior entry valid. Disable or reconfigure to drop state handles, evidence and counters. Session::replay_counts reports hits and misses. Operation limits and cancellation apply before lookup. A terminal session cannot advance. Each hit returns a separate prediction and a shared successor.

The immutable Program borrow, single context and fixed evaluation policy bind the entry to the exact model and initial interpretation. The key also requires the same action index and representation-sensitive state identity. Equal hashes alone are insufficient. Model or external generation changes require a new context. There is no stochastic or cross-domain replay. Cached predictions represent immediate transitions. History-dependent cumulative return, objective values and search depth are never inferred from them.

## One-change measurements

Median ns for reset plus one action on two arrays, 100,000 entities. Same input generator and deterministic trace. A and F are isolated reruns. B–E and G are separate release invocations on the same machine with a 1,500,000 KiB address-space limit. Some intermediate builds overlapped other activity. Use large differences and allocation counts, not fine rankings between builds. Raw p50/p95/p99, totals and allocation counts are in profile.jsonl for each variant.

| Variant | Quantified repeated | Quantified random | Local repeated | Local random | Snapshot |
|---|---:|---:|---:|---:|---:|
| A frozen |3998589|3675742|11553|11944|6262|
| B verified-parent checks |11820|13410|15538|14451|5081|
| C shared directory |4480118|4412686|7631|7986|51|
| D replay alone |2355047|5308727|2426556|31392|6877|
| E slice storage experiment |5070734|5495197|15914|15214|6134|
| F combined with replay enabled |566|8199|414|8339|60|
| G combined, cache cleared per call |7232|7426|7936|7361|31|
| H low reuse |—|8199|—|8339|—|

H is F's random trace, not an additional repetition. G includes explicit clearing and its counter reset. The global repeat trace hit 199/200, the random trace 1/200. Local hits were 1999/2000 and 21/2000 respectively. Starting empty, the 199 global random misses produced 198 replacements. Every lookup uses full equality or shared directory identity. The D result demonstrates the cost of checking equivalent but independently cloned directories. C makes that identity test cheap. Replay alone should not be used with the old representation.

On the combined build, the quantified repeated median was 0.566 µs versus 7.232 µs with forced cold entries. The randomized 8.199 µs includes near-continuous replacement. In the local repeated case 0.414 µs includes lookup, clone, reset and budget checks. It is an upper bound on lookup within that sample, not an isolated timer. Requested allocation averaged 149 B on the quantified repeated trace including the first miss and 19,636 B on the randomized trace. Retention is bounded to one input/output pair with shared chunks and one prediction. Standalone retained cache RSS was not resolved. No reward from duplicate queries counts as an independent episode.

The default is off because churn can hurt. Deep local stepping with the cache enabled took 8.999 µs versus 6.854 µs in A. Small local random steps also regressed (981 vs 840 ns at ten objects). The invariant shortcut and sharing do not require the transition cache. Session metadata, validated-parent facts, derived state and search arrivals are reused independently.

## Build audit

The initial B and C driver scripts changed during execution and stopped before measurement. A subsequent B build reused D's artifact during a shared Cargo target race. raw/B/discarded-duplicate.jsonl is excluded. The serial B replacement has no replay counters. The seven final profile binaries have distinct hashes in raw/variants.sha256. The final comparison uses isolated A and F. Repeat the builds serially.
