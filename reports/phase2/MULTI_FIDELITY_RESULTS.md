# Multi-Fidelity Results

## Measured unit economics

| Operation | Cost |
|---|---:|
| SQLite native update/dry-run | 6.2 µs |
| SQLite model transition | 17.6 µs |
| SQLite compile | 1.87 ms |
| Git modify | 31.5 µs |
| Git commit | 20.5 ms |
| Git merge | 54.9 ms |
| Git model transition | 0.55 µs |
| Git compile | 0.36 ms |
| SQLite freshness check | 0.33 ms |
| Git freshness check | 32 ms |

## Policy (`scripts/fidelity_router.py`)

The simplest policy that fits the evidence:

```
unmodeled/unsupported        → UNKNOWN
SQLite single-step candidate → native check (no model compile)
SQLite multi-step            → model plan + native verification
Git any consequential action → model plan; optional guard only for merge/commit
```

Estimated totals over the accepted plans (`router_results.json`):

| Domain | Tasks | Model total (µs) | Adaptive total (µs) | Native-verify total (µs) |
|---|---:|---:|---:|---:|
| SQLite | 30 | 62,168 | 61,713 | 61,713 |
| Git | 35 | 1,241,790 | 1,241,790 | 2,470,911 |

* SQLite: native verification saves only ~0.7% because compile (1.87 ms/task)
  dominates; the real saving is skipping compile for single-step decisions.
* Git: model verification is ~2× cheaper than native dry-run per plan action. Adding
  a 32 ms guard to every action would erase that gain; guard only high-cost
  merge/commit.
* This is a cost model over measured unit costs + actual task plans, **not** an
  end-to-end native-search baseline. Condition G was not implemented.

## Actual agent conditions (real environments, local Qwen 0.5B)

| Condition | Success | Native ops | Tokens | Wall time |
|---|---:|---:|---:|---:|
| A native agent | 8/19 | 63 | 15,605 | 427 s |
| B native guardrails | 7/19 | 105 | 16,542 | 401 s |
| C SafeDecisions verifier | 8/19 | **35** | 16,201 | 382 s |
| D verifier + one-step advisor | 8/19 | 35 | **22,319** | 579 s |
| F deterministic planner | **16/19** | **25** | **0** | ~1 s |

Interpretation:

* The verifier cut native attempts by **44%** and invalid attempts from 25 to 0 at the
  same success rate and ~4% extra tokens. It is a waste/safety win, not a success win.
* The advisor added **43% tokens** and no success; **REMOVE/SIMPLIFY**.
* Deterministic planning is dramatically better and cheaper than the 0.5B agent; the
  strongest retained decision intelligence is the planner, not the LLM integration.
* Single-step SQLite decisions are cheaper with direct native validation; multi-step
  Git decisions are where simulation is economically dominant.

## Decision

Retain a **small policy function/script**, not a routing subsystem. No fidelity
orchestration framework was added.
