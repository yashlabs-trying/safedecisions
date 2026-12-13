# Frozen comparison

The reference is 27c6ad84e1bac3083d5a412c949aa79f88930773. The Phase 10 branch and local clone target/phase11-reference are unchanged. The executable was checked against reports/phase10/raw/final/binary.sha256. See raw/host.txt for WSL hardware and toolchain. No paid compute or model calls.

| Check | Previously reported | Independent run |
|---|---:|---:|
| Dense prepared CLI |40 ms|41.00 ms|
| Sparse prepared CLI |86 ms|84.76 ms|
| Dense median peak RSS |3568 KiB|3468 KiB|
| Solvable noisy UCS expansions |805 → 5|805 → 5|
| Permitted external projections |1299 matched|1299 matched|
| Release tests |62|62|

The CLI figures are medians over ten exact input and witness hashes. The search compares the prior Phase 9 binary with Phase 10 against the bit-mask oracle. The real replay used actual disposable Git, SQLite, file and loopback service fixtures. Initial profiling and CPU stress overlapped release builds and external replay. They identify costs but are unsuitable for final speed ratios. The isolated series repeats each endpoint without those competing tasks.

## Stage A ranking

The instrumented 100,000-object profile has two arrays of 100,000 values. The top costs below have different denominators. Serialization is optional and does not occur in the in-process step. Nested stages must not be added.

| Boundary | Median | Allocation requested per call | Interpretation |
|---|---:|---:|---|
| Sparse Python encoding |249.93 ms|UNTESTED|60% of 416.57 ms input-through-CLI median |
| Decode JSON into generic values |30.71 ms|16,777,088 B|Keep full state outside the loop |
| Reset and step, quantified guard |16.10 ms|22,771 B|Local guard equivalent 15.56 µs, about 99.9% differential |
| Serialize scalar vector |2.22 ms|1,048,448 B|Use deltas at batch boundary |
| Rebuild chunks and hash |1.38 ms|3,218,768 B|Avoid materialization |
| Contiguous copy |545 µs|3,200,000 B|Shared snapshots already effective |
| Snapshot then write |9.26 µs|11,360 B|Copy pointer directory and one changed chunk |
| Read-only fork and drop |7.42 µs|3,128 B|About 48% of local reset and step |
| Cached hash read |31 ns|0 B|Near timer floor |

Data in raw/A/profile.jsonl includes initialization, transitive derived writes, short and long paths and allocation counters. The meter counts requested heap bytes including freed allocations. It adds atomic overhead and does not count allocator fragmentation. Initialization includes fixture construction. Exact internal graph traversal CPU shares and allocator CPU shares were not separately instrumented. No evidence demands replacing the existing topological order, exact state comparisons or the bounded search algorithm.
