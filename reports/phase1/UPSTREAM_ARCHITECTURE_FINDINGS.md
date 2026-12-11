# Upstream Architecture Findings

Read-only inspection only; no code was vendored. Findings are at the pinned commits
in `RESEARCH_ADOPTION_MATRIX.md`.

## Agent2World

* Layout: `src/agentic_world_model/` with `text2world_gen.py`,
  `agentic_world_framework.py`, `bytesized32_gen.py`, `mcts_gen.py`, and
  `consistency/{self_consistency,best_of_n,gif_mcts_generic}.py`; `src/agents/`
  contains LLM chat/research agents.
* Core idea: LLM agents iteratively construct and test executable world models,
  with consistency sampling and MCTS over candidate programs.
* Dependency profile: LLM calls, Python, benchmark environments.
* Relevant lesson: test synthesized models against executions; do not trust a single
  generation. We adopted the **testing** idea with native oracles, not the LLM
  pipeline.
* Not adopted: multi-agent synthesis, best-of-N, LLM MCTS — no local large-model
  budget and no need for model generation in Phase 1.

## SAM Learning

* Layout: `documentation/{conditional-sam,numeric-sam,ma-sam}.md`, `experiments/`
  with PDDL dataset generation and solvers, `planning/` learner modules.
* Core idea: learn safe action models (preconditions/effects) from trajectories,
  including conditional and universal effects, with conservative guarantees under
  classical planning assumptions.
* Relevant lesson: conservatism and explicit unknown. Our experiment
  (`ACTION_MODEL_LEARNING.md`) shows simple differencing overgeneralizes and a
  memorising learner has zero coverage; deterministic extraction is strictly better
  for schemas we can read.
* Not adopted: PDDL trajectory learner. It solves a different input problem
  (observations without schema) and adds a large dependency/assumption surface.

## Batfish

* Layout: `projects/{batfish,common,symbolic,bdd,question,coordinator}`; parses
  device configurations into a vendor-independent model and answers reachability/
  differential questions without device access.
* Core idea: **normalised IR + deterministic import + differential analysis** is the
  right architecture for infrastructure decisions.
* Adopted concept: small, deterministic importers that produce Graph IR, plus
  predicted-vs-actual differential projections against the real system.
* Not adopted: full parser/BDD/symbolic engine; our domains are SQLite and Git, and a
  lightweight projection suffices.

## WorldCoder

* Layout: `worldcoder/agent/synthesizer/{init_transit,refine_transit,synthesizer,...}`
  and `planner/{bfs,mcts}`.
* Core idea: synthesize an executable transition program, then plan with BFS/MCTS.
* Adopted: executable representation + integrated search (already in SafeDecisions).
* Rejected: LLM code synthesis. The Graph IR is smaller and type-checked; generated
  Python would add an execution sandbox and a correctness risk.

## Cedar / cedar-spec

* Cedar: Rust policy language, schema validator, differential/automated reasoning
  ecosystem. cedar-spec: formal specification/testing infrastructure.
* Adopted concept: schema/assumption validation and differential testing; conservative
  authorization (unknown/unsupported conditions are not permissive).
* Rejected: integrating a policy language/engine for this milestone. Our permission
  model is ordinary boolean state + invariants.

## FoundationDB / Sieve / Vidur / CEGAR

* FoundationDB: deterministic simulation + fault injection + replay is the gold
  standard for distributed correctness; too large for Phase 1 and unnecessary for
  deterministic local oracles. Receipts/replay are recommended for Phase 2.
* Sieve: controlled failures/traces; deferred until real deployments exist.
* Vidur: measured inference performance modeling; no GPU workload in Phase 1.
* CEGAR: counterexample-guided refinement is the natural Phase 2 extension once
  discrepancy records exist; Phase 1 intentionally stops at structured discrepancies.

## Cross-cutting finding

Every upstream system that is trustworthy separates **preparation** (import/synthesis,
which may be expensive or LLM-assisted) from **execution/analysis** (deterministic,
fast, offline). SafeDecisions already had that split; Phase 1 adds deterministic
preparation and native validation without touching the hot path.
