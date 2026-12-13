# Matched solver experiments

Run the industry and solver sections of scripts/phase9.py. See raw/industry.jsonl (475 rows), raw/solver.jsonl (50), allocation.jsonl and summary.json. OMP and OpenBLAS threads were one, CP-SAT workers one. No common enforced process-tree memory ceiling across all competitors. Host startup, encoding, Python imports and filesystem placement affect absolute timings.

Fast Downward 00e36209479b0159b3880ac9d73a19fcd57883e5 ran release A* LM-cut with finite-fact PDDL translation and grounding. Rust ran UCS. 25/25 cost ties and physical verifications per side. Cold integrated planning medians 3,260.67 ms vs 20.93 ms, p95 4,030.44 vs 35.56. Wall including verification and execution, excluding fixture setup, 3,396.94 vs 160.50 ms. No evidence of Fast Downward superiority on these small inputs. Larger heuristic workloads and warm translator reuse remain untested.

OR-Tools 9.15.6755 and Rust each returned 165 feasible and 45 infeasible outcomes over five passes of 42 unit allocation cases. Median warm adapter total 0.584 ms vs native CLI 23.849 ms. This is an integration comparison. OR-Tools also handled min-cost flow and vector CP-SAT in the exhaustive suite and solved five barrier schedules optimally. The native matcher covers a narrower problem.

| Dense size | Native CLI | Native match/order | OR cold Python | OR warm construction and solve | OR solve only |
|---|---:|---:|---:|---:|---:|
|10|26.33|0.006|618.05|0.191|0.026|
|50|32.08|0.015|732.96|1.645|0.137|
|100|50.33|0.062|474.53|3.517|0.388|
|250|239.26|0.248|490.74|21.096|2.928|
|500|767.84|1.035|564.50|88.081|12.077|

Five medians in ms per density point on identical unit-cost graphs and DAGs. The OR cold path includes compact JSON serialization and Python harness imports. Native CLI consumes previously prepared verbose JSON and includes model verification. Both are independently replayed externally. Native internal match/order excludes shape validation. It was faster than LSAP solve here. Warm OR integration won throughout. Cold native was faster through 250, with encoding and launch asymmetries. No general solver ranking or weighted native advantage.
