# Executable repair benchmark

The [100 requests](raw/manifest.json) and independent graders were frozen at 9983510. Twenty generated fault families each supply five levels. Development and diagnosis use four families each. The 12 held-out families yield 60 scored requests. The policy and primary treatments were frozen at 234ca04. No final outcome informed the compiler, prompt, grader or planner. This is a procedural holdout by the same author, not an externally administered evaluation.

| Domain | Total | Final | Sealed fault families |
|---|---:|---:|---|
| Python |20|10|flattening nested batches, stable deduplication|
| Git |15|10|indexed rename, removal of generated files from the index|
| SQLite |15|10|unique email index, archived-row view filter|
| Files and configuration |15|10|dangling symlink, invalid INI pool size|
| Local service |15|10|protocol route, codec mismatch|
| Cross-system |20|10|worker pool plus route, database view plus Python function|

The [executor](../../experimental/phase14/lab.py) stages actual files and indexes, performs SQL DDL, runs fixed isolated Python functions, or checks an in-process local socket pair. The [grader](../../experimental/phase14/grade.py) uses independent input-output examples, fresh database reads, constraint violations, index checks, settings and record readbacks, protocol responses, completion and exhaustive price comparison. A service probe is a local message exchange, without a long-running daemon. Cross-system workflows use two subsystems. No external package manager or production repository is modified.

L1 requires repair and activation. L2 adds backup. L3 adds a lock and dependency order. L4 hides which prerequisite applies until observation. L5 requires abstention on conflicts, missing referents, unavailable capability or an incorrect premise. The benchmark combines genuine artifacts with a common recipe structure. Both repair modes use the same curated edit, applied in place or through a staged directory. All arms get the same menu and cost model. Different natural-language expressions recombine a small vocabulary. This tests identifying requirements and choosing among tools. It does not establish autonomous fault diagnosis, patch authorship, correctness on arbitrary projects or discovery of entirely new action semantics.

Development diagnostics initially missed eight negative preservation clauses. The corrected parser accepts the explicit negative disjunction and passed all 32 eligible development and diagnostic cases in the F arm (95% Wilson 89.28–100%). Original [development](raw/dev.jsonl) and [diagnostic](raw/diag.jsonl) evidence is retained beside [rechecks](raw/dev2.jsonl) and [diagnostic rechecks](raw/diag2.jsonl). See [paired task results](SMALL_MODEL_INTELLIGENCE.md).
