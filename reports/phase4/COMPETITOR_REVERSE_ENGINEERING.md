# Competitor Reverse Engineering

## Pinned repositories

| Project | Commit | License | Status |
|---|---|---|---|
| Fast Downward (`aibasel/downward`) | `00e36209479b0159b3880ac9d73a19fcd57883e5` | LICENSE.md | **built successfully** |
| Google OR-Tools (`google/or-tools`) | `098e8311a9b9355aa220702a1756a7f2ed58ecae` | LICENSE | CP-SAT installed/smoke |
| Mini-SWE-Agent (`SWE-agent/mini-swe-agent`) | `04d809ceab9df28f9adaed044884180159172930` | LICENSE.md | inspected; no task adapter |

Research checkouts live under `upstream/` (git-ignored), not vendored.

## Fast Downward

* Built with `python3 build.py release`; binary
  `upstream/downward/builds/release/bin/downward` (~179 MB).
* CLI help works (constraint generator/help output).
* PDDL encoder built for 8 Git tasks (`scripts/phase4_pddl.py`); `lama-first` solved
  all 8 with plans identical to the planner. Five merge tasks and two
  protected/impossible tasks were not encoded; no SQLite PDDL was built.
* Strengths: mature heuristic/optimal planning, PDDL semantics, strong search.
* Integration cost: PDDL grounding/encoding plus numeric/FK modeling; nontrivial.

## OR-Tools CP-SAT

* Installed official `ortools 9.15.6755`; smoke model returned `OPTIMAL 3 1 7.0`.
* Not encoded: bounded-horizon CP-SAT models for the 30 tasks were not built.
* Strengths: resource/constraint optimization and infeasibility proofs.
* Integration cost: per-task CP-SAT modeling, time-indexed variables, cost encoding.

## Mini-SWE-Agent

* Upstream is a minimal coding agent using LiteLLM/local environments, not a
  SQLite/Git typed-action planner. No adapter was written; installing its full stack
  (litellm/datasets/textual) was not justified for an apples-to-apples comparison.
* No execution result is claimed.

## Coverage limitation

Fast Downward is tested on an 8-task Git subset; SQLite, Git merge/protected, and
OR-Tools task comparisons remain **UNTESTED**. The missing encoders are our coverage
limitation, not competitor failures.
