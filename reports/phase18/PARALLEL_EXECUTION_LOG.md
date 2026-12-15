# Parallel Execution Log (Honest)

The available execution environment is a **single coding agent with shell tools**, not a runtime that can launch three genuinely independent reasoning subagents. I did not pretend independent worker agents were launched.

Closest available parallel mechanism used:
- Four isolated Git worktrees/branches created from `846f330`: RALib, cvc5, Stitch, coordinator.
- Native builds/tests were executed as separate OS processes; at times multiple shell commands were started in parallel (e.g., RALib Maven build, Stitch cargo build, cvc5 pip install), but the experimental design, code authoring and result interpretation were performed by one agent.
- Worker experimental implementations were kept isolated; results frozen and committed on worker branches (`e355dcf`, `6efe0d7`, `ffa31af`) before V3 was exposed to the combined candidate. V3 manifest was frozen at coordinator commit `53f6088`; combined candidate branch `research/phase18-combined-candidate` at `757554f`.
- No writes to production Phase17/Rust core; no push. Parallelism did not reduce total CPU/memory; measurements report serial per-experiment times in isolation where available.
