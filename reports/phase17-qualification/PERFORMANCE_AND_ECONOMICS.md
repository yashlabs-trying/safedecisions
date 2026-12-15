# Performance and End-to-End Computational Economics

## Full lifecycle measurements (new V2)

Targets: v2-fami-002 (simple resource_gate), v2-real-110 (actual SQLite trigger), v2-real-115 (actual filesystem), v2-real-105 (SQLite UNIQUE, failed model). Costs from `raw/v2_economics.json`; simulation is Python learned model `.step` over 80-step trajectories; direct is actual V2World execution; warm simulation measured for n=1,10,100 and extrapolated for 1000/10000 (clearly marked in raw); cold includes discovery actions/interactions and wall, RSS delta/peak, native compile.

| Env | Model success @80 | Discovery wall / actions / interactions | Sim ms/traj | Direct ms/traj | Cold start s | Break-even trajectories | Max amortized speedup | Native compile |
|---|---:|---|---:|---:|---:|---:|---:|---|
| v2-fami-002 | True | 0.40s / 232 / 508 | 0.201 | 0.058 | 0.403 | None | None | True |
| v2-real-110 | True | 0.17s / 215 / 460 | 0.226 | 4.572 | 0.166 | 38.125895202583145 | 20.26387785110965 | True |
| v2-real-115 | True | 3.92s / 250 / 560 | 0.229 | 14.496 | 3.916 | 274.4662575723778 | 63.4385576351794 | True |
| v2-real-105 | False | 2.61s / 250 / 544 | 0.244 | 3.276 | 2.608 | 860.004852122698 | 13.411610359792668 | True |

- In-memory Python environments are faster to execute directly than through learning+simulation (no break-even for resource_gate); learned simulation is not universally cheaper.
- Real software break-even depends on operation cost: SQLite-trigger ~38 trajectories and filesystem ~274 trajectories for 80-step workloads; amortized speedups ~20×/63× on this benchmark interface, but cold start includes 0.17s/3.92s discovery and 250/whatever actions/interactions; git/coupled-count transitions timed out.
- Native Rust GraphIR compile succeeded for all four tested specs; native `run` requests were aborted at first rejected action on random schedules (`run_ok=False`), so native throughput on full schedule was not obtained; raw Rust throughput must not be equated with end-to-end system speed.
- Core benchmark (Phase17 raw) remains fast (Rust unchanged); 68/68 tests pass. No general 3× end-to-end target achieved: PASS only on repeated expensive-software workloads with stated scope.

## Workloads 1, 10, 100, 1,000, 10,000

Raw `simulation`/`direct_environment` entries contain 1/10/100 measured and 1000/10000 extrapolated (see `v2_economics.json`). Cold cost dominates one-off tasks; amortized speedup only appears for high per-step direct cost at n above break-even. Cost per correct completed 80-step trajectory (cold) is only defined for successful models; e.g. resource_gate cold ~0.403s vs direct ~0.058ms single trajectory (learning is far more expensive for one trajectory), while real software becomes economical only at hundreds of trajectories. API V1 3× target: **FAIL/PARTIAL (workload-dependent, not general)**.
