# Feature Survival Ledger

| Feature | Problem | Baseline | Simplest alternative | Correctness | Measured benefit | Runtime cost | Memory | Deps | Complexity | Real-world value | Decision |
|---|---|---|---|---|---:|---:|---|---|---|---|
| Epoch dirty scratch | Per-transition O(n) alloc/clear | Baseline 65.8 µs @10k/1 | Sparse changed list | 900k differential; 0 mismatches | ~1.5× (with usual path 7.4×) | lowers | +0.24 MB scratch | 0 | ~80 LOC | indirect | **KEEP** |
| Direct per-object scheduling | Scans all n objects per foreach rule | 44.0 µs @10k/1 | Build object list from changed slots | differential | **5.3×** @1k/1, 4.9× @10k/1 | lowers | small `objs` vec | 0 | ~40 LOC | indirect | **KEEP** |
| Incremental int/count aggregates | O(n) aggregate @1.96k TPS | 1.58k TPS @10k/1 | Maintain delta | exact int; 400k agg differential | **70×** @10k/1; 13.7× @10k/100 | lowers | target slot only | 0 | ~150 LOC + analysis | high (global objectives) | **KEEP WITH RESTRICTIONS** (int sum/count, global target, local bound body; real/min/max fallback) |
| Adaptive full recompute | Dense changes slower than reference | 0.64× ref @100/100 | Threshold on changed fraction | adaptive vs non-adaptive differential | 1.21× vs baseline dense; still 0.87× ref | +1 comparison | none | 0 | ~30 LOC | indirect | **KEEP** (25% threshold) |
| Unary constant-fold fix | `-1`→`1`, `!x`→`x` | bug | none | 3 new tests; fixed 15/280 mismatches | correctness | compile-time only | none | 0 | 5 LOC | high | **KEEP** |
| `global_int` benchmark workload | No aggregate optimization target | — | Use real aggregate | — | measures 70× | bench only | bench only | 0 | ~60 LOC | evidence | **KEEP** |
| SQLite importer/validator + harness | No executable domain | Graph tasks | Manual SQL scripts | 40/40 initial, 1575/1575 fidelity | planning/verification; **no CPU saving** | offline only | scripts | Python stdlib, SQLite | ~500 LOC Python | high for safety, low for speed | **KEEP WITH RESTRICTIONS** (documented subset) |
| Git importer + harness | Second executable domain | none | direct Git scripting | 40/40 initial, 1080/1080 fidelity | 35/35 plans; huge cost win vs commits/merges | offline only | scripts | Git CLI | ~450 LOC Python | high | **KEEP WITH RESTRICTIONS** |
| Action-model learner | Avoid schema authoring | Deterministic importer | Differencing | 91.4% success (12 wrong); exact 0% coverage | none over importer (100%) | offline | — | none | ~250 LOC | negative (false success risk) | **DEFER / REMOVE from product** (script kept as evidence only) |
| LLM-assisted compiler | Natural-language modeling | Manual/schema | Deterministic import | untested | unproven | tokens | — | local LLM | high | unknown | **BLOCKED/DEFER** |
| Verification receipts / drift | Stale state/assumption failure | none | Revalidate before act | demo shows divergence | safety necessary | offline | — | 0 | medium | high | **DEFER (Phase 2)** |
| Relational multi-axis IR | Relations | One-axis encoding works | Explicit relation entities | works | no need demonstrated | would add | — | 0 | high | none yet | **REJECT for Phase 1** |
| Parallel search | Search latency | single-thread | none | — | not measured as bottleneck | — | — | 0 | medium | low now | **DEFER** |
| FoundationDB/Sieve/Vidur integrations | distributed/fault/perf modeling | — | local oracles | — | — | — | — | huge | — | none now | **REJECT/DEFER** |
| CEGAR refinement | Model repair | discrepancy records | none | — | — | — | — | SAT/SMT | very high | Phase 2 | **DEFER** |

No rejected implementation remains on the engine's hot path. The learner is not linked
or invoked by the engine or the task runners; it exists only as an experiment script
whose negative result is documented.
