# 09 — Long-Horizon Execution Process

- `LearnedWorldModel.step` (`phase17/model.py`): takes state tuple/action label; evaluates precondition over current state; if accepted applies all state effects simultaneously from pre-state; then recomputes derived rules in topological order from post-state; computes reward/termination/invariants. No environment access; no hidden state beyond tuple; no history unless encoded.
- Native path: `compile_graph_ir()` produces Graph IR DomainSpec (global variables v0..vN, state/derived rules, one action per grounded label) -> Rust `Program::compile` (`src/compile.rs`) -> `ReferenceExecutor`/`IncrementalExecutor` (`src/exec.rs`); state persistence is the executor's typed state slots; incremental executor recomputes dependent rules only; snapshot/session copies COW state (`state.rs`, `session.rs`). No environmental state is injected.
- `examples/phase17_driver.rs` wraps unchanged core; its `run` aborts on first rejected action, so valid-schedule tests were used for exact GraphIR fidelity.
- **Resynchronization distinction:** Phase17-Q `qualification/evaluate_v2.py:evaluate_model` loops `state=tuple(row["state"])` from ground truth after every modeled action. Its "construction success"/"transition accuracy" are one-step predictions conditioned on truth state (resynchronized/closed-loop prediction), not open-loop rollout. Phase17 original `model_matches_world` similarly sets `state=exp_state`. Strict open-loop V2 run advanced state from model's own predicted state: 57/120 complete80 (47.5%), mean transition accuracy73.9% (Phase17-Q `reports/phase17-qualification/raw/v2_open_loop_all.json`). Phase17 exact learned controls 18/18 through10,000 used Rust open-loop on generated valid schedules.
- `QualifiedSimulator.simulate(adaptive=True)` uses model state only; abstains/UNKNOWN on terminal status/alternatives/unvalidated rule; does not correct state. `DriftMonitor` separately predicts then executes real action and compares; not integrated into discovery.
- Exact Graph IR diagnostic specs (oracle injection) executed 1000/1000 transitions through Rust with zero first errors; exact execution has no numerical/error accumulation for tested integer/bool rules.

## Correct state vs resynchronized vs open-loop table

| Condition | Next state source | V2 measured |
|---|---|---:|
| Exact known/injected Graph IR | model state | 8/8 failed envs 1000/1000 |
| Learned model, resynchronized single-step | truth after each action | 56/120 two-trajectory exact construction |
| Learned model, strict open-loop | model's own predictions | 57/120 complete80; mean accuracy73.9% |
| Learned model, open-loop long on successful V2 | model | 52/56 complete80, 36/48 complete10k |
| Closed-loop/reality-conditioned | truth every step | Not simulation; must not be reported as open-loop |
