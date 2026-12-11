# Complexity Audit (Phase 2 vs a737b09)

## Core (Rust)

| Metric | Phase 1 | Phase 2 | Delta |
|---|---:|---:|---:|
| Rust production lines | 6,630 | 6,630 | **0** |
| Binary | 1,505,192 B | 1,505,192 B | **0** |
| Core dependencies | 2 | 2 | **0** |
| Rust tests | 36 | 36 | 0 |
| New Rust modules | — | — | 0 |
| Config options | — | — | 0 |
| Execution paths in core | — | — | 0 |

The hot path is untouched. No feature in Phase 2 is linked into the engine.

## Optional preparation/validation (Python)

| Metric | Phase 1 | Phase 2 |
|---|---:|---:|
| Python script lines | 2,130 | 3,606 |
| New scripts | — | freshness, receipts, drift qualification, agent benchmark, router analysis, abstraction profile, phase2 metrics |

Added Python is ~1,476 lines. It covers fingerprints, receipts/guards, drift tests,
the real-agent harness, and cost analysis. It is the main maintenance surface.

## What was not built

No HTTP/MCP service, no agent framework, no plugin SDK, no scheduler, no CEGAR
implementation, no parallel search, no additional domains, no dashboards/auth/billing,
no LLM compiler.

## Duplication / simplification opportunities

* `sqlite_world.py` and `git_world.py` share `cli`, projection, and task helpers; could
  be consolidated if this layer becomes permanent.
* The agent harness includes an advisor mode that is not recommended; remove the mode
  if the harness is retained, keeping verifier/planner modes.
* Freshness fingerprints could cache model/binary digests across checks (already
  cached in agent/guard paths; drift tests pass cached digests).

## Verdict

Core complexity unchanged; optional evaluation/guard code grew materially. The
mandatory system remains lightweight and offline. The optional Python layer must be
treated as tooling, not as the product core, until it is consolidated.
