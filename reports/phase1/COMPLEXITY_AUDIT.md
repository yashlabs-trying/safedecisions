# Complexity Audit

## Core engine

| Metric | Baseline `a90c012` | Phase 1 | Delta |
|---|---:|---:|---:|
| Rust source lines | 5,769 | 6,630 | +861 (+14.9%) |
| Rust test lines | 566 | 722 | +156 |
| Binary | 1,448,024 B | 1,505,192 B | +57,168 B (+3.9%) |
| Core dependencies | serde, serde_json | unchanged | **0 new** |
| Rust modules | 10 | 10 (no new production module) | 0 |
| CLI commands | 10 | 12 (`actions`, `ablate`, `benchspec` added; usage) | +2 |
| Tests | 33 | 36 | +3 files/tests |

Core changes are concentrated in:
* `exec.rs`: scratch, direct scheduling, adaptive, aggregate fast path (~+220 lines).
* `compile.rs`: aggregate analysis (~+130 lines).
* `expr.rs`: unary-fold correctness fix.
* `bench.rs`/`main.rs`: int-aggregate workload, ablation, in-process spec timing.

No new trait hierarchy, service, database, plugin system, or dependency was added. The
transition path is still a single interpreter over `CExpr`.

## Optional preparation/validation code (not linked into the engine)

| Script | Lines | Purpose |
|---|---:|---|
| `sqlite_world.py` | ~520 | subset importer/validator + 40-task native benchmark |
| `git_world.py` | ~470 | Git model + 40-task native benchmark |
| `action_learning.py` | ~230 | learning experiment (no retained model) |
| `cost_measure.py`, `plan_stats.py`, `phase1_metrics.py`, probes | ~250 | measurement/analysis |
| Operator/analysis scripts | ~600 | baseline/ablation/fidelity helpers |

This is a **material maintenance surface (~2.1k Python lines)** even though it is
optional. Much of it is domain harness code (repo setup, projections, task
catalogues). It does not slow or complicate the Rust engine, but it should be
consolidated (shared `cli`, `projection`, `task` helpers) if it becomes a permanent
product component.

## Simplification opportunities taken / not taken

* No duplicate executor: reference and incremental remain the only two paths, and the
  adaptive path reuses rule compilation.
* Only one aggregate fast path with a conservative eligibility test; no generalized
  aggregation framework.
* No new state representation; chunked COW unchanged.
* Not simplified: the two Python harnesses duplicate some helpers. Deferred because
  they are validation tools; consolidation is a Phase 2 housekeeping task if retained.

## Dead/experimental code

* No experimental code remains on the engine hot path.
* The learner script is retained solely as reproducible evidence and is not imported by
  the engine or the task runners. It is explicitly marked DEFER/REMOVE in the ledger.

## Verdict

Complexity grew ~15% in the core for 5–7× sparse speedups, 13–70× supported aggregate
speedups, and real-world qualification. Binary growth is 3.9%, dependencies unchanged.
The core remains comprehensible; the optional Python validation layer is the main
maintenance burden.
