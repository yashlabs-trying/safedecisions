# Performance and Economics

Environment: Apple M5, 16 GB unified memory, macOS arm64, Rust 1.100.1 release build, Python 3.12 venv with native wheels, CPU-only, headless. Raw data: `raw/performance_results.json`, `raw/branch_*_results.json`, `raw/bridge_demo_results.json`.

## Measured throughput and latency
| System / workload | Workload | Result |
|---|---|---:|
| Spatial IR core (free fall RK4) | 100,000 steps dt=0.01 (measured 3 runs) | 0.585M steps/s best |
| Spatial IR core (damped oscillator) | 100,000 steps | 0.447M steps/s best |
| Spatial IR core (harmonic) | 100,000 steps | 0.538M steps/s best |
| Core parse / validate / compile / init | free-fall world | 398 µs / 331 µs / 105 µs / n/a init |
| Core consistency monitor overhead | trajectory build + monitor / simulation | ratio 0.17–0.23 |
| Native headless Rapier bounce (2 bodies + ground) | 50,000 steps dt=0.002 | median 3.92M, best 4.89M steps/s; RSS ~2.8 MB; build 0.33 ms |
| Spatial IR→Rapier same bounce | 50,000 steps dt=0.002 | median 1.68M, best 1.81M steps/s; RSS ~6.3 MB; compile 0.46 ms |
| Spatial IR→Rapier pendulum | 50,000 steps dt=0.001 | median 470k steps/s; RSS ~3.7 MB; compile 0.11 ms |
| Native MuJoCo 4.1.0 pendulum (Python loop) | 50,000 steps dt=0.001 | ~975k steps/s (includes Python loop); process RSS ~50 MB |
| SciPy DOP853 damped oscillator | 1000 s physical, adaptive high-order | 13.6 ms, 570 adaptive steps, 7,742 function evals — not equivalent fixed-step work |
| OpenModelica `omc` | availability | unavailable; no measurement |
| USDA / Scenic-subset import via CLI process | 10 runs each | median 3.53 ms / 2.46 ms (includes process startup) |
| Mechanism discovery mean | sealed B=1000, 36 envs | 0.026 s/env; cost/success 0.0348 s |
| Physics qualification suite | 68 scenarios | total 0.53 s; 0.0078 s/scenario |

## Branching economics
Core: 10/100/1000/10,000 snapshots ~0.51/0.21/0.16/0.11 µs per snapshot in release measurement; state bytes ~139 per branch (lower bound); fork/restore deterministic, zero contamination. Rapier: 10/100/1000/10,000 branches snapshot ~10.6/1.93/2.96/1.51 µs, ~3,284 bytes per branch, byte-exact replay, zero contamination. Shared immutable model memory via Arc; mutable backend state never shared. For thousands of futures, Rapier snapshot/restore per branch is ~1.5 µs vs ~460 µs world compile (~300× cheaper branch construction than recompiling), supporting cheap parallel rollouts.

## What the numbers do and do not show
- We do **not** claim an advantage over physics engines merely because rendering is disabled: native Rapier and MuJoCo were already fully headless in comparisons. Spatial IR→Rapier is ~2.3× slower than calling Rapier directly on the identical bounce scene (parse/compile, actions/observations, bookkeeping). Core core engine is fast for small ODEs but tree-walked expression evaluation is slower than native systems or adaptive SciPy for linear systems.
- Scene representation/discovery layers are construction-time costs; online execution uses compiled model state; cold-start compile/import is sub-millisecond to few milliseconds. Discovery cost is small for these synthetic small systems but would grow with state dimension/feature count (bounded search).
- Cost per correct trajectory is not directly comparable across differing fidelity and solver assumptions; reported table is transparent about settings.
- Memory per branch for Rapier is serialized-byte estimate plus live world overhead not fully profiled; core peak RSS 113–154 MB for benchmark binaries includes process/runtime baseline.
