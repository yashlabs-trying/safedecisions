# Upstream Benchmark Reproduction

## Method

Harness: `scripts/upstream_bench.py`. It bypasses `RDDLEnv` rendering (pygame is
blocked on this host by Windows Smart App Control) and calls `RDDLSimulator`
directly — the same transition code path that `RDDLEnv.step` uses
(`env.py:270-277`).

For each step:
* start from `sampler.noop_actions`,
* select one random non-default action slot,
* sample a valid value for its declared range,
* call `sampler.step(actions)`.

Warm-up: 100 steps. Measured: 500 steps after warm-up (the first SysAdmin probe used
1000). Action generation and invariant/reward/clone costs are measured separately.
States are grounded dicts (`keep_tensors=False`).

### Environment

| Item | Value |
|---|---|
| CPU | Intel Core i5-1155G7, 4C/8T |
| RAM | 16 GB |
| OS | Windows 11 (10.0.26300) |
| Python | 3.13.15 |
| NumPy | 2.5.5 |
| pyRDDLGym | 3.0 @ `97ed0cd5919f51eb97842eb4c485391a33eebcd8` |
| Seed | 1234 |
| Upstream data | `rddlrepository` @ `c7c4ec2` |

Raw JSON: `reports/raw_upstream/{SysAdmin,Wildfire,Traffic}_instance10.json`.

## Results — instance 10

| Domain | Grounded values (measured) | Reported grounded | Transitions/s (measured) | Reported steps/s | Ratio |
|---|---:|---:|---:|---:|---:|
| SysAdmin (MDP) | **2,652** | 2,652 | **6,269** | 7,482 | 0.84× |
| Wildfire (MDP) | **1,552** | 1,552 | **2,370** | 4,468 | 0.53× |
| Traffic (MDP) | **6,140** | 6,140 | **655** | 1,561 | 0.42× |

The **grounded-value counts reproduce exactly**, which validates that the same
domain/instance and grounding semantics were used. Throughput is lower on this
hardware and action policy; it is the same order of magnitude.

### Component timings (instance 10, 500 steps)

| Domain | Compile | Reset | State dict copy | Reward eval | Invariant eval | Action gen |
|---|---:|---:|---:|---:|---:|---:|
| SysAdmin | 28.7 ms | 14.8 µs | 1.0 µs | 15.6 µs | 0.2 µs | 24 µs |
| Wildfire | 35.6 ms | 25.2 µs | 1.0 µs | 130.0 µs | 0.5 µs | 17 µs |
| Traffic | 31.0 ms | 25.2 µs | 1.0 µs | 60.8 µs | 0.3 µs | 18 µs |

Observations:

* Compilation is fast (tens of ms) because the regex reader + PLY parser + numpy
  tracing are efficient for these sizes.
* A transition is dominated by CPF sampling, not by cloning (~1 µs).
* Invariant evaluation is ~0 because these MDP instances have no invariants.
* Reward evaluation is not free (15–130 µs) because it aggregates over entities.
* `Traffic` is slowest per transition despite fewer grounded values than `SysAdmin`
  (6,140 vs 2,652): its CPFs contain heavier relational structure and more
  aggregation/sampling work per step. Grounded count alone does not predict cost.

## Variability and caveats

* Measurements are single-process, single-run medians of a timed loop; no
  confidence intervals. Run-to-run variation was observed in the low tens of
  percent on this laptop (see the 1000-step SysAdmin probe at 6,624 vs the
  500-step probe at 6,269).
* The reported upstream numbers were produced on different hardware and likely a
  different action policy; they are observations, not a controlled baseline.
* Peak memory was **not** instrumented (`tracemalloc`/RSS not captured). This is a
  gap versus the requested methodology.
* No semantically equivalent SafeDecisions model exists for these RDDL domains, so
  these numbers are **not** used for a cross-engine speedup claim. Cross-engine
  comparisons in this project are against our own reference executor.

## Why this matters for our claims

The upstream dependency is a vectorized numpy interpreter with full CPF
recomputation per step and no copy-on-write branching or integrated verification.
That is the gap SafeDecisions targets: compile structural dependencies once, then
(a) recompute only affected rules, (b) branch in O(chunks), and (c) verify before
acting. We do **not** claim equivalence on these RDDL benchmarks; we claim a
different, narrower model family with stronger execution/verification properties.
