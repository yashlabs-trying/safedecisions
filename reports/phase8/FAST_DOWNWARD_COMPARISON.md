# Fast Downward

Use `FD_ROOT=/path/to/downward OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 scripts/phase8_industry.py`
with release 00e36209479b0159b3880ac9d73a19fcd57883e5 and OR-Tools 9.15.6755.
The finite equality model becomes STRIPS facts with explicit deletes and costs.
The objective is minimum total action cost. Rust UCS and A* with LM-cut each
passed all 25 independent application checks at identical cost. Results in
`raw/industry.jsonl` include plans, process timings and evidence. Five seeds per
family, separate disposable instances, single-thread solvers, ten-second CLI limit.

| Domain | Rust plan / total ms | Fast Downward plan / total ms |
|---|---:|---:|
| Git |31.55 / 402.40|4805.70 / 5212.07|
| SQLite |29.91 / 79.17|4688.18 / 4733.64|
| HTTP |30.44 / 1256.00|4892.97 / 5865.23|
| Files |23.28 / 114.65|4063.48 / 4134.07|
| Cross |30.44 / 1619.74|4224.06 / 5723.34|

These are cold CLI medians including extraction, translation, grounding and process
startup. Total also includes guarded execution and verification. Setup is excluded.
Fast Downward's Python launch and file access on a Windows-mounted WSL filesystem
are expensive. The first Git trial reports only 0.327 ms of actual search.
No general search speed ranking follows. The Rust expansion cap and unbounded
within-time FD search are different. No measured Fast Downward end-to-end win on
these small cases. Larger general sequential problems were not compared.
