# Upstream Reverse Engineering — pyRDDLGym and Related Repositories

All upstream checkouts were preserved unmodified under `upstream/` (git-ignored,
not vendored). This report records what was actually inspected and reproduced.

## 1. Pinned sources

| Repository | Commit | Version | License |
|---|---|---|---|
| `pyRDDLGym` | `97ed0cd5919f51eb97842eb4c485391a33eebcd8` | 3.0 | MIT |
| `pyRDDLGym-jax` | `e4bfe700dd6ab9275175a68fc46d66de513834ac` | pyRDDLGym>=3.0 | see repo |
| `pyRDDLGym-prost` | `248d5d24d66ef7cfe9c7fbc0745d8d16d6b081d8` | — | see repo |
| `pyRDDLGym-gurobi` | `d5159436133e27e7060573224b9895d21decaf99` | 0.2 | see repo |
| `rddlrepository` | `c7c4ec2c63d31e2e749ea8e113739d3a2dcc56ef` | 3.0 | see repo |

`pyRDDLGym` dependencies (pyproject.toml): `ply`, `pillow>=9.2.0`,
`matplotlib>=3.5.0`, `numpy>=1.22`, `gymnasium`, `pygame-ce`, `termcolor`; Python
`>=3.9,<3.15`. `pyRDDLGym-jax` adds `jax>=0.9.0`, `optax`, `softjax`.
`pyRDDLGym-gurobi` requires `gurobipy` (commercial license).

## 2. Compilation and execution lifecycle

```
RDDL text
  └─ RDDLReader (core/parser/reader.py:18-45)      removes comments, concatenates
  └─ RDDLParser  (core/parser/parser.py, PLY LALR)
  └─ RDDLLiftedModel (core/compiler/model.py:886+)  lifted AST, types, CPFs
  └─ RDDLValueInitializer (core/compiler/initializer.py:9-60)  defaults/init
  └─ RDDLLevelAnalysis (core/compiler/levels.py:320-370)       CPF topo levels
  └─ RDDLObjectsTracer (core/compiler/tracer.py)               caches numpy plans
  └─ RDDLSimulator._compile (core/simulator.py:142-181)
        cpfs flattened in level order (155-161)
        init schedule traced (164-166)
        action noop tensors (171-175)
  └─ RDDLEnv (core/env.py:38-157)  Gym wrapper, bounds from RDDLConstraints
```

### Execution path of one transition (`RDDLSimulator.step`, simulator.py:476-544)

1. `subs.update(actions)` (483-484).
2. Iterate CPFs in level order; each CPF is sampled recursively and written back to
   `subs` with `writeable=False` (486-498).
3. Reward = `float(self._sample(rddl.reward, subs))` (500-501, 408-410).
4. State swap: `subs[state] = subs[next_state]` (503-508); observation assembly
   (523-541); terminal check (543, 398-406).

`RDDLEnv.step` (env.py:254-303) additionally:
* prepares actions and enforces the max-non-default-action count (270-273),
* checks action preconditions (272-273),
* checks state invariants and **truncates** the episode on violation (284-285),
* truncates at horizon (299-301).

### Three complete transitions traced

1. **Reset / initial state** — `RDDLEnv.reset` (env.py:305-325) → `sim.reset`
   (simulator.py:412-449) → `sample_init_state` (451-464). Init expressions are
   evaluated in the traced schedule and written with `write_init_state` (466-474).
2. **SysAdmin reboot transition, instance 10** — action tensor `reboot(?c)` is
   merged into `subs`; the single CPF `running'(?c)` is evaluated. When
   `reboot(?c)` is true the branch returns `KronDelta(true)`; otherwise `Bernoulli`
   with a `sum_{?y}` over the 50×50 `CONNECTED` non-fluent
   (simulator.py:570-599 for dispatch, 828-841 for aggregation,
   1018-1135 for `KronDelta`/`Bernoulli`). The state swap is at 505-508.
3. **SysAdmin no-op stochastic transition** — same CPF with `reboot` false and
   `running` true evaluates the aggregated Bernoulli; `running'` is drawn and
   swapped. Reward is `sum(?c) running - REBOOT-PENALTY*reboot` evaluated by
   `_sample_aggregation`/`_sample_arithmetic`.

## 3. Expression evaluation

* Dispatch is a string-tag chain in `_sample_expr` (simulator.py:570-599):
  `constant, pvar, arithmetic, relational, boolean, aggregation, func, pyfunc,
  control, randomvar, randomvector, matrix`.
* `pvar` evaluation slices/reshapes/broadcasts cached numpy plans
  (simulator.py:608-640).
* Aggregations evaluate the whole argument tensor then reduce over cached axes
  (simulator.py:828-841).
* `if` short-circuits only when all predicate elements are equal; mixed batches
  evaluate **both** arms and select with `np.where` (simulator.py:966-987).
  This is why closed issue #238 is only partially fixed in the vectorized case.
* CPFs are compiled to numpy arrays per lifted pvar; there is no bytecode or JIT in
  the numpy backend.

## 4. Constraints, bounds, intervals

* `RDDLConstraints` (constraints.py:7-87) derives Gym bounds.
* `_parse_bounds` handles `forall`, conjunction, and top-level relational forms
  (constraints.py:107-144); relational parsing evaluates the non-fluent side and
  builds slices (146-228).
* There is **no integration with interval analysis**; `intervals.py` is a separate
  72 KB subsystem (`RDDLIntervalAnalysis`) and constraints are computed
  independently. This corresponds to open issue #244.
* Literal-index bound parsing is partially handled (218-228) but the open issue
  #241 reports incorrect bounds when a type has multiple objects.

## 5. Dependency analysis and grounding

* `RDDLLevelAnalysis` builds a dependency graph over CPFs and topologically sorts
  it (`levels.py:320-370`), with cycle detection in `_sort_variables`
  (`levels.py:616-640`).
* `RDDLObjectsTracer` (62 KB) performs object grounding and caches slicing /
  broadcasting / einsum plans; this is the lifted→tensor compilation stage.
* `RDDLGrounder` (`grounder.py:77-133, 286-351`) produces a fully grounded model
  and level→CPF maps.
* Initial values: defaults `{int:0, real:0.0, bool:false}` and numpy dtype mapping
  (`initializer.py:17-27`).

## 6. Upstream issue audit (as of the pinned commit)

| Issue | State | Independent finding |
|---|---|---|
| #259 forward simulation / A* / MCTS | closed (question) | Direct forward stepping works (`sim.step`), and our benchmark uses it. Upstream provides no built-in search/planner; optional planners live in separate packages. |
| #241 constraints with literals | open | Constraint bound extraction still has the reported literal/multi-object weakness (constraints.py:146-228). Not exercised by our benchmark domains (no constraints). |
| #244 interval ∩ constraints | open | Confirmed: `intervals.py` and `constraints.py` are independent subsystems. |
| #273 seed management in server | closed | `RDDLSimServer` now accepts `seed` and calls `env.seed(seed)` (server.py:26,43-44). Default is still `None`; `sampler.reset` itself does not reseed. Partially addressed. |
| #254 large `data.json` truncation | closed | No serialization code was modified/inspected for this claim; treated as closed, not independently reproduced. |
| #238 branched exceptions in vectorized ops | closed | Partially true: `_sample_if` short-circuits only when the predicate tensor is uniform; mixed predicates still evaluate both branches and use `np.where` (simulator.py:966-987). |

## 7. Ownership / memory model (upstream)

* State and all fluents live in `subs: Dict[str, np.ndarray|scalar]`; grounded
  observations are dictionaries of Python scalars.
* Arrays written into `subs` are flagged `writeable=False` (simulator.py:496-498;
  init values at 60-63), so transitions allocate new arrays rather than mutating
  old ones.
* `RDDLEnv.step` returns `obs = self.state`, a copy of the dict (`simulator.py:184-186`).
  There is no copy-on-write structure; snapshotting a state means copying the dict
  (and any arrays the caller touches).

## 8. Architectural differences from SafeDecisions

| Concern | pyRDDLGym | SafeDecisions |
|---|---|---|
| Input | RDDL (lifted, relational, stochastic) | Versioned JSON Graph IR (typed, one entity axis) |
| Execution | Recursive numpy expression interpreter, full evaluation | Compiled `CExpr`, reference full recompute + incremental dirty scheduler |
| Rules | CPFs + derived/interm fluents, level order | Derived rules with static dependencies + topo levels |
| Stochasticity | 30+ distributions | Deterministic milestone (explicitly deferred) |
| Branching | Dict copy | Chunked copy-on-write + exact hash |
| Planning | External (PROST, JaxPlan, Gurobi) | Integrated BFS/UCS/A*/beam/MCTS |
| Verification | Preconditions/invariants checked during step | Pre-flight verdicts, exhaustive bounded lookahead, counterexamples |
| Concurrency | Single process (server wrapper) | Single-threaded core; deterministic |

Upstream is a mature, general stochastic RDDL simulator. SafeDecisions is narrower in
language coverage but adds compile-time dependency analysis, incremental execution,
copy-on-write branching, integrated search, and explicit safety verdicts.
