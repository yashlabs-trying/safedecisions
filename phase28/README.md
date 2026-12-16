# Phase 28 compositional discovery

This research package adds a second entry point to the Phase 27 learner. It reuses the evidence store, prediction gate, snapshot lineage and optional Graph IR export. The Phase 27 public interface and Rust core are unchanged.

## Run locally

From the repository root with Python, NumPy, SciPy and a C++17 compiler installed, run the following commands. The benchmark uses POSIX fork. Qualification used Linux, CPython 3.12.16 and GCC 14.2.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
python -m phase28.build
python -m unittest -v phase27.test_discovery phase28.test_discovery
python -m phase28.bench.run --jobs 4 --out phase28/runs/local --check
```

Choose a new output directory for each run. The build compiles both native fitters. The runner writes per-world records and a summary. The check compares metrics and trace digests with [expected.json](bench/expected.json), excluding CPU time.

## Try one environment

```python
from phase27.bench.run import BlackBox, HERE, worlds
from phase27.export import to_phase17
from phase28.discovery import construct_phase28

w = next(x for x in worlds.read(HERE / "fixed.json") if x["family"] == "modular")
d = construct_phase28(BlackBox(w), "demo")
print(d.status, d.reason, list(d.rollout(["a", "b", "c", "d"])))
if d.model is not None:
    graph = to_phase17(d).compile_graph_ir()
```

The example returns a provisional model with outputs 21, 22, 0, 2. Export requires a closed graph of at most 48 reachable states and raises ValueError on disagreement or overflow. The integration tests exercise Python translation. The native Rust runtime was not retested.

Use a deterministic environment with independent snapshots, four distinct action labels, one integer observation in [0, 2^53), accepted actions, zero reward, no termination and no invariant violations. The learner accepts budgets from 0 to 100 and refuses below 83. It defaults to 100. Only use isolated environments where exploratory actions are safe.

## How it works

- **Replay** keeps Phase 27's probes and candidates, then tests additional programs on the same evidence and ranks the combined set. Added priors include guarded updates, periodic rules, boolean memory and bounded queues and stacks. The grammar remains finite.
- **Active** changes the initial probes and searches for follow-up actions that distinguish competing programs. This can lose candidates that Replay retains. Try `mode="active", strict=False` for the benchmark's Active arm.
- **Strict Replay** is the default. Strict mode refuses when the search reports truncation or incomplete enumeration. Otherwise, all surviving programs must agree on the next output. Rollout ends at the first unsupported step. Agreement can still be wrong when the correct explanation is missing. A provisional prediction provides no safety guarantee.
- **Single-choice experiments** use `strict=False` to follow the top-ranked survivor. The P27, Replay and Active rows below all use that setting. The Strict row isolates the effect of enabling the gate on Replay.

## Qualification results

The original trial's two held-out sets of 420 synthetic worlds were reused for regression. The learner gets 100 actions per world. Each exact result requires both open-loop trajectories to match every output through the stated horizon. A refusal fails exact completion. Coverage counts answered steps out of all requested steps. Error counts wrong answers divided by answered steps. Both rates use the first 80 steps.

| Strategy | Exact 80 / 840 | Exact 1,000 / 840 | Coverage | Error | Equivalent program in pool | Equivalent top choice |
|---|---:|---:|---:|---:|---:|---:|
| P27 | 241 | 119 | 43.45% | 2.86% | 148 | 105 |
| Replay | 363 | 231 | 74.40% | 2.50% | 324 | 217 |
| Active | 386 | 250 | 65.95% | 2.11% | 295 | 237 |
| Strict Replay | 186 | 164 | 34.03% | 1.78% | — | — |

Equivalence is a separate post-run audit of the single-choice arms. An independent descriptor interpreter explores reachable pairs of model and true states until the first equivalent candidate or exhaustion. It aborts above 50,000 pairs per candidate. The learner has no access to this check. Passing two test trajectories alone does not establish equivalence.

| Regression set | P27 | Replay | Active | Strict Replay |
|---|---:|---:|---:|---:|
| Fixed 500, exact 80 / exact 1,000 | 259 / 150 | 289 / 176 | 328 / 202 | 229 / 126 |
| Audit 100, exact 80 / exact 1,000 | 51 / 29 | 57 / 34 | 65 / 41 | 44 / 23 |

All 5,760 runs completed. For the 4,320 runs shared with the standalone trial, the recorded probes, outputs, ordered candidates and first equivalent ranks matched. CPU time was measured without a one-second cutoff. 34 runs exceeded one CPU second, with a maximum of about 2.37 seconds for discovery and rollout.

**Limits.** Active improved overall exact completion but regressed on counters from 131 to 118 of 200 at 80 steps. For the 200 novel cases, all three single-choice arms completed only 18 at 1,000 steps. The default gate reduced error while covering only about one third of requested steps. These reused synthetic tests leave generalization to new mechanisms and production readiness unproven.
