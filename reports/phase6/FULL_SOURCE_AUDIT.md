# Full Source Audit

## Production changes

| File | Change |
|---|---|
| `src/assign.rs` | new ~217-line native matching/dependency fast path |
| `src/main.rs` | spec-aware dispatch from `cmd_plan`; ~12 lines |
| `src/search.rs` | `Assign` algorithm label/dispatch guard; ~5 lines |
| `src/lib.rs` | module registration; 1 line |
| `Cargo.toml` / `Cargo.lock` | **unchanged** |

Production source lines: 6,640 before; ~6,857 after. No production dependency was added.
Binary size: ~1.52 MB release.

## Module audit

* Simulation core, compiler, executor, verifier: unchanged; still the sole native
  semantic path.
* Existing A*/BFS/UCS/beam/MCTS: retained as fallback for non-assignment tasks.
* `assign.rs`: narrow, schema-gated; no benchmark paths in production.
* Generic search remains used by Phase 3/4 SQLite/Git tasks.
* No duplicate solver implementation: the fast path emits actions into the existing
  verifier and executor.

## Dead/redundant code

No production module was removed. No measured duplicate wrapper, unused dependency, or
dead production path was found. One unused import/warning from the new module was
removed. Benchmark harness scripts remain outside production builds.

## Verification

* 9 existing Rust unit tests pass.
* 3 new matching/order tests pass.
* Native `checkplan` remains the final authority; assignment output is not trusted
  without verification.

## Residual complexity

The new module is specialized. If future task classes add costs, multi-unit capacity, or
sequential state, they must not be routed to it; the dispatcher falls back unless the
exact schema shape matches.
