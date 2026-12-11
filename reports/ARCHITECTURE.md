# Architecture

## Design invariants

1. **No model calls on the transition path.** The engine has zero LLM/token cost.
2. **Correctness oracle first.** A simple full-recomputation executor exists and is
   differential-tested against the optimized executor.
3. **Explicit semantics.** Every ordering decision is documented and enforced by the
   compiler.
4. **Minimal dependencies.** `serde` + `serde_json` only.
5. **Offline.** After `cargo build`, everything runs locally.

## Module graph

```
                 ┌──────────────────────────────────────────────┐
  spec.json ───▶ │ ir.rs (serde schema)                          │
                 └───────────────┬──────────────────────────────┘
                                 ▼
                 ┌──────────────────────────────────────────────┐
                 │ expr.rs  tokenizer · parser · CExpr · eval    │
                 └───────────────┬──────────────────────────────┘
                                 ▼
                 ┌──────────────────────────────────────────────┐
                 │ compile.rs                                    │
                 │  types · slots · grounding · deps · topo      │
                 └───────┬───────────────────────┬──────────────┘
                         ▼                       ▼
         ┌────────────────────────┐   ┌──────────────────────────┐
         │ exec.rs                │   │ state.rs                 │
         │ ReferenceExecutor      │   │ chunked COW State        │
         │ IncrementalExecutor    │   │ incremental hash         │
         └───────┬────────────────┘   └────────────┬─────────────┘
                 ▼                                 ▼
      ┌────────────────────┐            ┌──────────────────────┐
      │ verify.rs          │            │ search.rs            │
      │ SAFE/UNSAFE/UNKNOWN│            │ BFS/UCS/A*/beam/MCTS │
      └─────────┬──────────┘            └──────────┬───────────┘
                └──────────────┬────────────────────┘
                               ▼
                     ┌──────────────────┐
                     │ bench.rs         │
                     │ taskgen.rs       │
                     │ main.rs (CLI)    │
                     └──────────────────┘
```

## Data model at runtime (`Program`)

* `vars: Vec<VarInfo>` — name, kind, static type, entity axis, `n`, `base` slot,
  default, bounds, provenance, compiled init.
* contiguous slot allocation; `slot_var: Vec<usize>` maps slot → variable.
* `actions: Vec<Action>` — fully grounded; each carries compiled preconditions,
  permission requirements, and effect assignments.
* `rules: Vec<Rule>` — topologically ordered; each carries compiled `CExpr`,
  whole-variable deps, concrete-slot deps, and per-object bound deps.
* `invariants`, `terminations`, `reward`, `goal`, `heuristic` — compiled `CExpr`.
* `num_binds` — number of aggregate/foreach bindings; evaluation allocates a small
  integer environment.

## Execution APIs

```rust
// reference (oracle)
let r = ReferenceExecutor::new(&prog);
let s0: Vec<Value> = r.initial_state()?;
let out: StepOutcome = r.step(&s0, action)?;   // Vec<Value>, reward, invariants, ...

// incremental
let i = IncrementalExecutor::new(&prog);
let s0: State = i.initial_state()?;
let out: StateStep = i.step(&s0, action)?;     // new State, counters, ...

// search
let plan: PlanResult = search::plan(&prog, &s0, &SearchConfig::default())?;

// verification
let v: Verdict = verify::check_action(&prog, &s0, action_id)?;
let v: Verdict = verify::check_action_lookahead(&prog, &s0, id, horizon, budget)?;
let v: Verdict = verify::check_plan(&prog, &s0, &ids)?;
let v: Verdict = verify::check_reachability(&prog, &s0, "x > 3", horizon, budget)?;
let c: CompareResult = verify::compare(&prog, &s0, &ids, horizon, budget)?;
```

`IncrementalExecutor::step` reports `rules_evaluated`, `rule_slots_evaluated`, and
`changed_slots`, which are used by the benchmark and ablation reports.

## Error model

`EngineError` distinguishes `Parse`, `Type`, `Unsupported`, `Eval`, `Overflow`,
`DivisionByZero`, `ActionRejected`, `InvariantViolation`, `Cycle`, `Budget`, `Io`,
`Internal`. Nothing is coerced to zero/false/safe. Verification turns evaluation
failures into `UNKNOWN`; policy violations into `UNSAFE`.

## CLI

`compile/inspect, simulate, plan, verify, checkplan, reach, compare, branch, bench,
taskgen, tasks`. All emit JSON; `compile --json` emits the full variable/action
table. Lists use `;` because grounded labels contain commas.

## Determinism and concurrency

* Core is single-threaded. Parallel lookahead is **not implemented** (not claimed).
* No global mutable state; executors are cheap structs over `&Program`.
* `State` is `Send + Sync`-safe (only `Arc<Vec<Value>>` and `usize/u64`), so callers
  can move branches across threads; the engine does not spawn threads itself.

## What was deliberately not built

No graph database, no microservices, no message broker, no Kubernetes operator, no
JIT/LLVM, no distributed infrastructure. Compilation is a single in-process pass;
execution is an interpreter over a compact `CExpr` tree. The benchmarks justified
the incremental/COW work; no evidence justified code generation or a service.
