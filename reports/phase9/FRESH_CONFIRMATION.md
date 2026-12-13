# Post-freeze confirmation

Architecture a9b5028, manifest 54c9b6b. Thirty new combinations of existing fixture templates, with changed topology, seeds, tenant counts, ordering alternatives, events and costs. No new domain family or independent external benchmark author. The host verifier reads committed content and consumer behavior, data and constraints, files and HTTP invoice responses. It does not consult the planner result. Run fresh with scripts/phase9.py. Original raw/fresh.jsonl retained.

| Family | Verified | Bounded no plan | Unsupported | Budget | Unknown |
|---|---:|---:|---:|---:|---:|
| Git |4|1|0|0|0|
| SQLite |4|1|0|0|0|
| Configuration |3|0|1|0|1|
| Live services |4|0|0|1|0|
| Four systems |8|2|0|0|0|

First pass 23/30 completed, 23/24 expected feasible, six expected abstentions, one unknown. Zero global infeasibility proofs. Thirteen verified recoveries. No observed incorrect success or unauthorized execution. Total summed trial time 17.43 s. The fixture runner recorded wall time and operations, without per-case process-tree sampling. The separate soak measures tree consumption. Cases use scheduled physical mutations and rollback of an injected migration failure. No instruction-level race coverage.

Zero-based case 12 (seed 915076) failed before planning because the harness attempted to read the intentionally missing settings file. The test-only correction selects the existing manifest for the same-content replacement when settings is absent. Engine and sealed task unchanged. raw/supplement.jsonl records that separate 101 ms run, one detected change, a retry and verified clear, settings, manifest and generation operations. The supplementary pass is excluded from the frozen score. To replay the original injector use scripts/phase9_cases.py at 54c9b6b.
