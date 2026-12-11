# SafeDecisions

**Compile once. Simulate cheaply. Explore intelligently. Verify before acting.**

SafeDecisions is a high-performance, offline graph simulation and decision engine for
AI agents. A typed, versioned Graph IR is compiled into an executable program; the
compiled program supports:

* a **reference full-recomputation executor** (correctness oracle),
* an **incremental causal executor** that only recomputes rules affected by a change,
* **chunked copy-on-write state** for cheap snapshots and counterfactual branching,
* **integrated planners** (BFS, uniform-cost, A*, beam, MCTS),
* **pre-flight safety verification** with `SAFE` / `UNSAFE` / `UNKNOWN` verdicts and
  machine-checkable counterexample traces,
* a **zero-LLM-token transition path** (the engine never calls a model).

> Status: this is a validated research/engineering foundation, not production
> software. See `reports/FINAL_ENGINEERING_VERDICT.md` for exactly what is and is
> not supported.

## Why

Language models are good at proposing structure and decisions, but they are a poor
and expensive engine for exploring thousands of consequences. SafeDecisions separates
structural intelligence from environment execution: a model/person authors a typed
model once, and the engine simulates and verifies decisions locally at zero token
cost.

## Quick start

### Build

The engine is Rust + `serde`/`serde_json` only (no JIT, no graph DB, no services).

```bash
cargo test --release        # 33 tests (differential, COW, search, verification, adversarial)
cargo build --release
```

**Windows note.** On this development host Windows *Smart App Control* blocks
unsigned, freshly compiled executables (including `cargo` build scripts). Development
and all reported measurements were therefore performed inside **WSL2 Ubuntu**:

```bash
wsl -d Ubuntu -e bash -lc 'cd /mnt/c/Users/yashs/safedecisions && \
  export PATH=$HOME/.cargo/bin:$PATH CARGO_TARGET_DIR=$HOME/sd-target && \
  cargo run --release -- compile examples/inference_scaling.json'
```

On macOS/Linux (or Windows with Smart App Control off) plain `cargo build` works.

### Use

```bash
B=target/release/safedecisions      # or $HOME/sd-target/release/safedecisions on WSL

$B compile   examples/inference_scaling.json
$B simulate  examples/inference_scaling.json --actions 'scale(api,1);set_load(api,9.0)' --steps 3
$B plan      examples/inference_scaling.json --goal 'utilization <= 0.5' --algo bfs --horizon 6
$B verify    examples/inference_scaling.json --action 'scale(api,1)' --horizon 3
$B checkplan examples/inference_scaling.json --actions 'scale(api,1);set_load(api,9.0)'
$B reach     examples/inference_scaling.json --forbidden 'utilization > 1.0' --horizon 2
$B compare   examples/inference_scaling.json --actions 'scale(api,1);set_load(api,2.0);scale(api,4)'
$B branch    examples/inference_scaling.json
$B bench     --sizes 100,1000,10000 --batch 1,10,100 --reps 5
$B taskgen   --out tasks
$B tasks     --dir tasks --budget 20000
```

Grounded action labels contain commas, so lists use `;` as the separator:

```
--actions 'scale(api,1);set_load(api,9.0)'
```

## Graph IR in one example

```json
{
  "name": "inference_scaling",
  "types": { "Service": ["api", "worker"] },
  "constants": { "max_util": 0.9 },
  "variables": [
    { "name": "replicas", "kind": "state", "type": "int", "entity": "Service",
      "default": 2, "min": 0, "max": 8 },
    { "name": "load", "kind": "state", "type": "real", "entity": "Service",
      "default": 5.0, "min": 0.0 },
    { "name": "utilization", "kind": "derived", "type": "real", "default": 0.0 },
    { "name": "healthy", "kind": "derived", "type": "bool", "default": false }
  ],
  "rules": [
    { "target": "utilization",
      "expr": "sum(?s in Service, load(?s)) / sum(?s in Service, 4.0 * replicas(?s))" },
    { "target": "healthy", "expr": "utilization <= max_util" }
  ],
  "actions": [
    { "name": "scale",
      "params": [ { "name": "s", "type": "Service" },
                  { "name": "n", "type": "int", "min": 0, "max": 8 } ],
      "effects": [ { "target": "replicas", "index": "?s", "value": "?n" } ] }
  ],
  "invariants": [ "utilization <= max_util" ],
  "goal": "healthy",
  "reward": "sum(?s in Service, load(?s)) - 0.1 * sum(?s in Service, 4.0 * replicas(?s))",
  "horizon": 20
}
```

Full specification: `reports/GRAPH_IR_SPECIFICATION.md` and
`reports/TRANSITION_SEMANTICS.md`.

## Measured highlights (this host, WSL2, release)

| Workload | Result |
|---|---|
| Differential transitions (reference vs incremental) | **100,000**, zero mismatches |
| Sparse incremental speedup, 10,000 entities, 1 changed | **14.1×** |
| Sparse incremental throughput, 10,000 entities, 1 changed | **~19,300 transitions/s** |
| Globally coupled workload (aggregate every step) | **~2.2×**, limited by O(n) aggregation |
| Fork latency, 10,000 entities | **~7 µs** |
| Branch memory reduction (512 one-write branches, 10k entities) | **99.6%** |
| Generated local tasks | **100** (88 planned + independently verified; 12 exhaustively no-plan; 0 false SAFE) |
| Real-model 30 tasks (Qwen2.5-0.5B, local CPU) | planner **27/30** (0 tokens) vs one-step-sim **15/30**, unassisted **13/30**, preconditions **7/30**; **9** unsafe model plans had a safe planner alternative |
| LLM tokens per transition | **0** |

Break-even was measured: when ~100% of a 100-entity state changes, incremental
execution is **slower** (0.64×) than full recomputation. See
`reports/LOCAL_BENCHMARK_RESULTS.md`.

## Repository layout

```
src/
  ir.rs        versioned Graph IR schema
  expr.rs      expression language, parser, compiled form
  compile.rs   type checking, grounding, dependency + topological analysis
  state.rs     chunked copy-on-write state
  exec.rs      reference executor + incremental causal executor
  verify.rs    SAFE/UNSAFE/UNKNOWN, counterexamples, comparison
  search.rs    BFS, UCS, A*, beam, MCTS
  bench.rs     scaling benchmarks
  taskgen.rs   100-task generator + independent replay runner
  main.rs      CLI
examples/      runnable models
tasks/         100 generated task specifications
tests/         differential (100k), COW, search, verification, adversarial
scripts/       upstream benchmark reproduction + WSL helpers
reports/       engineering reports and raw measurements
```

## Honest limitations

* The IR supports **one entity axis per variable**; relational (multi-axis) fluents
  are not supported.
* Incremental execution is sound but **global aggregates and global invariants are
  O(n)** every step. They bound the achievable speedup; an incrementally maintained
  aggregate is future work.
* The **100 tasks are generated, parameterized structural tasks**, not 100
  independently authored industrial scenarios. They are independently replayed but
  are not equivalent to RDDL benchmarks.
* **No LLM-assisted compiler** was built. The real-model study used one small
  local model (Qwen2.5-0.5B-Instruct) on 30 generated tasks; it is not evidence about
  larger models. No Gymnasium/Python RL binding or Q-learning qualification was built.
* Importers (Kubernetes/OpenAPI/Terraform/SQL/IAM) and drift detection are **not
  implemented** in this milestone.
* A `SAFE` verdict is relative to the declared model, horizon, and scope. It is not
  a proof about the real world. See `reports/SAFETY_VERIFICATION.md`.

## License

MIT. Upstream research repositories were inspected read-only and remain under their
own licenses; they are not vendored into this repository.
