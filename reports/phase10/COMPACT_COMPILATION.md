# Track B

Use `safedecisions match file.json` for unit assignment v1. Graph IR and the plan command remain available.

```json
{"version":1,"slots":2,"dependencies":[[],[0]],"compatibility":"complete"}
```

For explicit compatibility replace "complete" with `{"rows":[[1,0],[1]]}`. Jobs w0 and w1 each take one unused compatible slot once. Every listed predecessor must finish first. All jobs are mandatory and each assignment costs one. No variable costs, extra constraints, alternative goals, dynamic eligibility, optional jobs or nonunit capacities. Extra fields are rejected. A caller cannot silently discard a Graph IR rule when choosing this representation.

src/compact.rs Assignment::parse accepts at most 4 MiB, 1–10,000 jobs and slots, at most 300,000 explicit compatibility edges and separately 300,000 dependency entries. It checks indices, duplicates and row counts. For complete compatibility, n ≤ m guarantees a diagonal injection. If n > m no injection exists. This avoids expanding up to 100 million implicit edges. A cycle prevents completion independent of which slots are used. Sparse arrays preserve input order and action IDs. Flat edge lists repeat the job ID and bitsets lose arbitrary row order without extra metadata. Neither was benchmarked or shipped.

src/assign.rs supplies the existing matcher and ordering algorithm. Assignment::solve decodes the original row-major action IDs and checks prerequisites, choice, slot uniqueness and job coverage against the source. Every successful plan costs n. tests/phase10.rs compares all 512 binary three-by-three matrices to a permutation oracle. scripts/phase10.py replays every measured answer through the existing independent Python checker and checks IDs. Witness hashes agree across all measured versions within each shape. The three dense sizes above 500 have compact data only. No general Graph IR equivalence beyond this template.

## Cold processes

Five alternating repeats per available tag. Medians in ms, RSS in KiB. CLI includes process launch through output capture with prepared input. Stages can overlap. The compact command times decode, validation and compilation together. Their individual times are UNTESTED.

| Workload | Bytes | Load | Compile | Select | Combined compact front end | Solve | Verify | CLI | RSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dense 500 Phase 9 |108945975|937.23|147.58|81.56|—|1.27|0.57|1232.80|335148|
| Dense 500 verbose final |108945975|1293.58|156.68|93.13|—|1.18|2.71|1738.30|335136|
| Dense 500 compact |3858|—|—|—|3.92|1.49|1.31|40.05|3568|
| Sparse 10k Phase 9 |35760474|449.43|231.19|55.51|—|5.91|104.55|887.17|111304|
| Sparse 10k verbose final |35760474|436.10|203.88|57.16|—|3.94|46.79|815.24|111308|
| Sparse 10k compact |502006|—|—|—|15.75|8.25|14.33|86.38|8716|
| Dense 10k compact |90886|—|—|—|7.67|4.19|6.80|65.09|6232|

Dense 500 prepared CLI ranges were 921–1787, 1117–1922 and 34–61 ms respectively. The verbose regression matters. The compact reduction is 99.9965% in bytes and 98.9% in RSS. The smaller shape avoids constructing 250,000 action records. The baseline's loading stage alone was 239 times the entire compact front end.

## Generation through verification

Independent five-run measurements from raw/final/generation.jsonl. Each total was measured directly including SHA-256 input readback. Replay adds Python result decoding and checking. The timings in integration.jsonl reuse inputs and are unsuitable for estimating repeated generation variance.

| Shape | Build | Encode | Through CLI | Through external replay |
|---|---:|---:|---:|---:|
| Dense 500 Phase 9 |1935.41|8027.28|12247.04|12251.38|
| Dense 500 compact |0.92|16.96|57.39|62.19|
| Sparse 10k Phase 9 |510.40|3071.42|4501.78|4576.60|
| Sparse 10k compact |27.64|129.39|232.54|306.54|

The sparse target holds only with prepared input. Python encoding remains costly. Generation preserves the original verbose formatting. Compression ratios include whitespace and the change of schema.

## Reuse and competition

examples/reuse.rs measured in-process parse plus solve versus already parsed solve with witness checks. Dense 500 went from 0.271 to 0.204 ms, sparse 10k from 24.22 to 9.98 ms and dense 10k from 15.34 to 3.93 ms. The 3× reuse target held for dense 10k and for health planning. The reuse experiment peaked at 13,096 KiB.

In raw/final/solver.jsonl OR-Tools dense 500 cold Python serialization, imports, construction and solving took 1145.92 ms. Warm construction and solving took 152.06 ms, solve alone 23.32 ms. Compact warm internal match/order took 0.044 ms. OR-Tools ingests explicit arcs and solves a more general priced problem. The cold adapters have different input boundaries. Both outputs undergo external replay outside their adapter timers. There is no matched full lifecycle OR-Tools generation measurement.

In industry.jsonl warm OR-Tools still beat the verbose Rust CLI on 210 historical unit tasks (0.87 vs 36.75 ms median adapter wall, 165 successes and 45 negatives each). Five scheduling runs were optimal with the specialized external backend. Fast Downward and Rust agreed on all 25 paired real release costs. Median planning / verified wall were 5031.83 / 5764.94 ms for Fast Downward and 37.97 / 300.76 ms for Rust. Translation and startup dominate this comparison. No claim of universal solver superiority.
