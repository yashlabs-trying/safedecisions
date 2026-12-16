# Phase 27 · Active discovery

This opt-in research package learns executable rules from branchable snapshots. It uses the Phase 17 environment and evidence store, returns Phase 20 gate predictions and exposes the model step interface used by Phase 26. Existing constructors and the Rust engine remain unchanged.

## Run from the repository root

Use Python 3.12 and a C++17 compiler. The Phase 26 compatibility test also uses the numerical packages from the earlier phases. The recorded run used Linux, CPython 3.12.16, GCC 14.2, NumPy 2.3.5 and SciPy 1.17.0. The native library is built locally. No model weights or API keys are required.

```sh
python -m phase27.build
python -m unittest -v phase27.test_discovery
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
python -m phase27.bench.run --out phase27/runs/local --jobs 4
python -m phase27.bench.check phase27/runs/local
```

The output directory must be new. The benchmark uses POSIX CPU timers and fork. The check compares scores, seeds, action traces, predictions and statuses to the recorded run. Machine-dependent timeouts can change results. Supply a new seed with `--seed` for a separate exploration run and skip the frozen comparison.

## Try the integration

```python
from phase27.bench.run import BlackBox, HERE, worlds
from phase27.discovery import construct_phase27
from phase27.export import to_phase17

example = next(w for w in worlds.read(HERE / "fixed.json") if w["family"] == "modular")
result = construct_phase27(BlackBox(example), "demo", strict=True)
print(result.status, result.reason, result.metrics["actions"])
print(list(result.rollout(["a", "b", "c", "d"])))
if result.model is not None:
    candidate = to_phase17(result)
    graph = candidate.compile_graph_ir()
    print(candidate.metadata, graph["name"])
```

For your own experiments pass a Phase 17 GenericEnvironment with four distinct string action labels and opaque immutable snapshots. Every valid action must return a new handle. Use an isolated deterministic sandbox with one nonnegative integer observation below 2^53, zero reward, no terminations and no invariant outputs. The constructor really performs experiments. Avoid live systems or irreversible actions. It records parent links and observed transitions in result.evidence. The simulator only receives the observation and action history.

## Configuration and limits

- The default mixed learner fits per-action arithmetic, clipping, bit operations, delayed outputs and a bounded hidden register. After 83 distinct initial actions, it can use the remaining budget to distinguish candidates by disagreement per action. Set active=False for the fixed probe schedule. Budgets above 100 are outside this implementation.
- Select family="efsm" or family="register" for individual components. Use family="finite" for the L#-style observation tree, with active=False for its original suffix strategy. The finite specialist must agree with the entire recorded tree. The automatic router and predictive-state prototype remain outside the integrated path.
- Strict mode is enabled by default. It abstains if the native register search reports truncation or if survivors diverge during prediction. The native search tries register bounds 2–48, increments −8 to +8 and low/high resets. Its limits are 4,096 returned programs and 450,000 partial assignments. A changing repeated-action trace is required. A missing candidate can fool every survivor. A finite specialist returns only one hypothesis.
- A result is UNKNOWN or PROVISIONAL. No path certifies safety. The gate stops the rollout at the first refusal. Check the emitted flag or compare prefix length with planned length. Setting strict=False selects a single provisional candidate for research comparisons.
- to_phase17 enumerates a closed reachable prediction graph of at most 48 states. It refuses any path with a disagreement or unsupported output. It checks every translated edge using the Phase 17 Python expression evaluator. This checks translation only. The native Rust driver was unavailable for this run.

## Qualification

Each exact score requires both the random and stress trajectory to match every step from reset without resynchronization. A refusal fails exact completion. Coverage is the fraction answered at 80 steps. Error is wrong among answered steps. All 2,880 world-method runs completed under the nominal one-second process CPU timer with a 100-action ceiling.

| Suite | Mode | Exact 80 | Exact 1,000 | Coverage | Error |
|---|---|---:|---:|---:|---:|
| SD500 | Fixed probes | 218/500 | 111/500 | 60.6% | 4.09% |
| SD500 | Active, single choice | 259/500 | 150/500 | 60.8% | 2.24% |
| SD500 | Strict default | 232/500 | 127/500 | 49.59% | 0.41% |
| Fresh registers | Active, single choice | 73/100 | 48/100 | 89% | 0.67% |
| Fresh registers | Strict default | 33/100 | 32/100 | 35.93% | 0% |
| Changed mechanisms | Active, single choice | 30/100 | 4/100 | 51% | 2.87% |
| Changed mechanisms | Strict default | 5/100 | 0/100 | 12.19% | 3.28% |
| Small state machines | Finite specialist | 17/20 | 17/20 | 100% | 0.59% |

The fixed, active and strict mixed modes matched the prototype's action and prediction traces on all 500 fixed cases each. The finite specialist now rejects provisional models contradicted by the last probes. Its actions matched 500/500 earlier traces and predictions matched 226/500. Exact 80 changed from 51 to 50. The fixed suite includes 100 late-trigger cases whose full mechanisms cannot be distinguished within the action budget. The active mix passes all 100 at 80 steps and none at 1,000.

The additional 220 cases are synthetic variations from the existing generator families. Eight overlaps in the first draw were replaced by rejecting matching common-input signatures from the two earlier 220-world blocks. This check does not establish semantic novelty. The final generator, historical signature exclusions, seed and all mode aggregates are in bench/. Per-world logs are regenerated locally.

**Research only.** Generalization to changed mechanisms and reliable abstention are unresolved. Do not promote these rules to autonomous decisions or RL training data.
