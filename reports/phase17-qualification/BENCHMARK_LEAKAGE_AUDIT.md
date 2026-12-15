# Benchmark Leakage and Prior-Knowledge Audit

## V2 independent benchmark isolation

- New generator `qualification/bench_v2.py` (research branch only); does **not** import `phase17.frozen_worlds` or `phase17.worlds`.
- Frozen manifest `qualification/benchmark_v2_manifest.json` SHA-256 `0c8f79e33c543051ebd7e88dd9ecd860fbac84ebd415a00335ab6423b2de6de0`, 120 environments across six categories, randomized action/entity names and parameters, seeds fixed.
- Simulator receives only `BenchAdapter` (observations, available action labels, execute, reset, snapshot/restore, counters). Hidden-state environments snapshot full hidden state in evaluator but observe only visible prefix.
- Ground truth transitions, rewards, invariants and hidden state live in evaluator process/functions; no source text or rule descriptions are passed to `discover_environment`. White-box mode metadata is available via `inspect()` only; Phase 17 discovery never calls `inspect()`, so it receives no extra advantage (all modes identical).
- Discovery/validation/test trajectories disjoint: discovery uses internal active probes; our test uses independent random seeds (manifest seed+900001/900002 for full; +910001 etc for modes); no test actions reused in discovery. State ground truth generated in fresh `V2World` per test.
- Note on evaluator self-correction: an initial pilot of V2 exposed an action-name mapping bug in our own benchmark (`rename` lookup direction), which made several actions rejected. We corrected the benchmark before freezing reported results and re-ran all V2 experiments; old pilot raw files were overwritten. The frozen manifest hash is unchanged because only action-label inversion was fixed in `V2World`.

## Prior knowledge actually used

- Flat, fully observed, fixed-length typed state vector (bool/int/real); no object identity/relational structure.
- Deterministic stationary transitions within validation scope; no hidden state in model class.
- Explicit action labels with finite grounded parameters (granularity supplied by interface).
- Reward/termination/invariants observable as scalar/list after each action.
- Rule grammar priors: unary/binary arithmetic including +,-,*, comparisons, Boolean logic, conditionals; derived variable detection; bounded decision trees. No modulo generation, no history/memory state, no entity-parameter lifting, no stochastic transition representation.

## Leakage verdict

No evidence of test-specific hardcoded rules or ground-truth access in the construction path. **However**, (1) ground-truth fixture modules (`phase17/frozen_worlds.py`, `phase17/worlds.py`) live inside the simulator package filesystem and should be separated in deployment; (2) construction is strongly shaped by the interface supplying full state (so-called hidden/latent failures are caused by deliberate partial observation in V2); (3) white/grey modes are not consumed by the constructor, so those conditions are effectively black-box only.
