# Long-Horizon Results

Strict open-loop evaluation only; 1000-action independent held-out schedule, fresh world; model state never resynchronized/hidden injected/oracle feedback after initial state.

## Complete trajectory counts by horizon at budget 500 (all envs per suite)

### Historical regression (36 envs)

| Config | @10 | @40 | @70 | @80 | @100 | @250 | @1000 | Accuracy@1000 | Hall@1000 | Coverage | False-SAFE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 24 | 23 | 23 | 23 | 23 | 22 | 17 | 78.6% | 14.1% | 91.6% | 3,485 |
| B | 27 | 26 | 26 | 26 | 26 | 25 | 20 | 85.6% | 6.0% | 91.1% | 1,968 |
| C | 25 | 25 | 25 | 25 | 25 | 24 | 24 | 82.3% | 6.8% | 88.3% | 2,157 |
| D | 26 | 26 | 26 | 26 | 26 | 26 | **26** | 84.4% | 5.0% | 88.8% | 1,599 |
| E | 26 | 26 | 26 | 26 | 26 | 26 | **26** | 81.6% | 5.15% | 86.0% | 1,595 |
| F | 26 | 26 | 26 | 26 | 26 | 26 | **26** | 81.6% | 5.15% | 86.0% | 1,595 |

### Sealed regression (32 envs)

| Config | @10 | @40 | @70 | @80 | @100 | @250 | @1000 | Accuracy@1000 | Hall@1000 | Coverage | False-SAFE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 18 | 16 | 15 | 14 | 14 | 13 | 10 | 73.5% | 15.7% | 87.1% | 3,363 |
| B | 18 | 18 | 17 | 17 | 17 | 16 | 13 | 78.2% | 7.5% | 84.5% | 2,006 |
| C | 15 | 15 | 14 | 14 | 14 | 14 | 13 | 73.7% | 8.4% | 80.4% | 2,150 |
| D | 17 | 17 | 16 | 16 | 16 | 16 | **14** | 75.7% | 8.1% | 82.4% | 2,121 |
| E | 15 | 15 | 14 | 14 | 14 | 14 | 12 | 63.2% | 9.5% | 69.9% | 2,115 |
| F | 15 | 15 | 14 | 14 | 14 | 14 | 12 | 63.2% | 9.5% | 69.9% | 2,115 |

### Fresh qualification (30 envs)

| Config | @10 | @40 | @70 | @80 | @100 | @250 | @1000 | Accuracy@1000 | Hall@1000 | Coverage | False-SAFE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 15 | 14 | 14 | 14 | 14 | 12 | 11 | 64.3% | 21.0% | 81.3% | 4,460 |
| B | 16 | 16 | 16 | 16 | 16 | 15 | 14 | 70.3% | 12.87% | 80.6% | 3,106 |
| C | 13 | 13 | 13 | 13 | 13 | 13 | 13 | 64.6% | 13.86% | 75.0% | 3,117 |
| D | 14 | 14 | 14 | 14 | 14 | 14 | 14 | 65.7% | 13.63% | 76.1% | 3,107 |
| E | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 55.7% | 13.55% | 64.4% | 2,620 |
| F | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 55.7% | 13.55% | 64.4% | 2,620 |

## Key observations

- **Historical long-horizon dramatically improved:** D/E/F complete1000 on **26/36** at budget500 vs A17, B20, C24; B improves via crash fix; C/D via longer verification; all six 80-pass/fail1000 proxies from audit fixed in C/D/E/F. Strict80 complete historical best26/36=72.2% (target85% not met).
- **Sealed regression:** B best overall (17/32 construction,13/32 complete1000), D 14/32, E/F12/32 due abstention/uncertainty; verification reserve/gating hurts sealed construction. Historical improvement doesn't transfer fully.
- **Fresh qualification:** B best (16/30 strict80=53.3%,14/30 complete1000=46.7%, accuracy70.3%, hall12.87%); verification C–F lower complete80/1000 (C13, D14, E/F12) and E/F coverage64.4% due uncertainty abstention. Target fresh strict1000 60% not met.
- **Conditional on construction success:** by definition complete80=100% for constructed models; transition accuracy among successful models is high (~99.7–100% historical; raw conditional metrics in records). This must not be reported as overall end-to-end; overall completion includes failed construction as failures.
- **First-error and traces:** `open_loop.first_emitted_error`/`first_failure` in raw records; `traces/*` preserve selected success/failure models/certificates; no numerical error propagation—exact reference remains sound.
- **E/F tradeoff:** historical E/F complete1000 26/36 with coverage86%, accuracy81.6%, hall5.15%; fresh E/F complete1000 12/30, coverage64.4%, accuracy55.7%, hall13.55%—safety gating reduces wrong predictions on some unresolved hidden models but lowers end-to-end success/coverage; not sufficient for API targets.
- **API target gap:** strict80 target85%: historical max72.2%, fresh max53.3%; strict1000 fresh target60%: max46.7%. Targets not met.
