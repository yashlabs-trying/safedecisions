# Fast Downward Comparison

## Status: TESTED on an encodable Git subset (8/15 tasks)

Fast Downward was cloned and built (`00e3620`, release build, ~179 MB). A PDDL encoder
was written in `scripts/phase4_pddl.py` and run with the official driver
(`fast-downward.py --build release --alias lama-first`), one task per process, 60 s
timeout.

## Encoding

* Domain: boolean `head(branch_file,value)` and `wt(branch_file,value)` predicates over
  6 branch-file slots and versions 0-3.
* Actions: `modify` (non-protected slots, versions 1-3), `revert`, `commit_main`,
  `commit_topic`.
* Goals: `head_main`, `head_topic`, `isolation`, and `clean_main` (disjunction over
  clean head/wt values).
* **Unsupported (7 tasks):** 5 `merge_*` tasks (conditional merge/conflict semantics not
  encoded) and 2 `protected` tasks (impossible by construction; excluded rather than
  given a PDDL goal).

## Results (8 supported tasks)

| Metric | Planner (A) | Fast Downward (`lama-first`) |
|---|---:|---:|
| Supported tasks | 8 | 8 |
| Solved | **8/8** | **8/8** |
| Plan length | 1-2 | 1-2 (identical) |
| Native operations | **14** | **14** (identical) |
| Wall time | ~2.9 s (estimated subset share) | 20.6 s |
| PDDL/model code | compiled IR | ~180 lines encoder + driver overhead |

Both systems found the same minimal plans on all 8 tasks. Fast Downward paid
per-task translator/driver startup and was roughly 7× slower end-to-end in this
small-state benchmark; its heuristic search had no difficult state space to exploit.

## Coverage caveat

This is **not** a 30-task comparison and does not test SQLite row/FK/uniqueness
constraints. It establishes that Fast Downward can reproduce the planner's Git plans
when the task is encodable. It does not establish superiority or inferiority on larger
structured spaces.

## Decision

**TESTED / TIE** on the encodable Git subset: same success and plan quality, higher
construction and runtime overhead for this small benchmark. Keep Fast Downward as an
optional backend candidate; the bottleneck is encoding, not search.
