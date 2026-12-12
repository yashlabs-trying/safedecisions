# Scaling Results

## Exact assignment scaling (all-edge deploy tasks)

| Workloads | Old A* | New native | CP-SAT |
|---:|---|---|---|
| 8 | 0.04 s | 0.012 s | 0.006 s |
| 10 | 0.15 s | 0.012 s | 0.003 s |
| 12 | 0.57 s | 0.011 s | 0.003 s |
| 16 | **8 s timeout** | 0.012 s | 0.005 s |
| 20 | timeout | 0.014 s | 0.013 s |
| 24 | timeout | 0.015 s | 0.017 s |
| 32 | timeout | 0.022 s | 0.063 s |
| 50 | timeout | 0.057 s | 0.135 s |
| 100 | timeout | 0.27 s | 1.57 s |
| 250 | timeout | **5.04 s** | 6.78 s |
| 500 | not run | **52.6 s** (under 60 s cap) | **UNKNOWN at 10 s** |
| 1000 | not run | not run | UNKNOWN at 10 s (Phase 5) |
| 10000 | not run | not run | not run |

## Interpretation

The old breakpoint was 16 workloads. The new native matcher solves 250 in 5 s and 500
in 52.6 s; CP-SAT hits its 10 s cap at 500. The new product is faster than CP-SAT at
250 and 500 in these single runs, but slower at the 42-task small suite.

## Not tested

Weighted assignment, multi-unit capacity, multi-resource constraints, dependency
conflicts beyond the simple DAG, sparse/dense graph families separately, 1,000 and
10,000 entity runs, and memory/RSS curves. The scaling result applies only to the
all-edge assignment class.
