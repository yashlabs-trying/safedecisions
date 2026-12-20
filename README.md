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
| Differential transitions (reference vs adaptive vs non-adaptive) | **900,000**, zero mismatches |
| Sparse incremental speedup, 10,000 entities, 1 changed | **7.4×** (A/B) |
| Sparse incremental throughput, 10,000 entities, 1 changed | **98k–112k transitions/s** |
| Integer aggregate throughput, 10,000 entities (incremental delta) | **111k transitions/s** (70× baseline) |
| Global real aggregate (still O(n)) | **~3.3k transitions/s** |
| Dense n=100/100 | 1.21× baseline but **0.87× reference** (not fully solved) |
| Fork latency, 10,000 entities | **~7 µs** |
| Branch memory reduction (512 one-write branches, 10k entities) | **99.6%** |
| Generated graph tasks | **100** (88 verified; 12 exhaustive no-plan; 0 false SAFE) |
| SQLite executable tasks | **40**; 1,575/1,575 predictions, 224/224 states, held-out 630/630; 0 false SAFE |
| Git executable tasks | **40**; 1,080/1,080 predictions, 880/880 states, held-out 432/432; 0 false SAFE |
| Real-model 30 graph tasks (Qwen2.5-0.5B, local CPU) | planner **27/30** (0 tokens) vs one-step-sim **15/30**, unassisted **13/30** |
| LLM tokens per transition | **0** |

Break-even is measured, not hidden: dense 100% mutation is **0.64×** the reference on
the old path (0.87× after adaptive), and for fast SQLite the model step (17.6 µs) is
**slower** than a native action (6.2 µs). For Git, a model step (0.55 µs) is orders of
magnitude cheaper than a commit (20.5 ms) or merge (54.9 ms). See
`reports/phase1/`.

## Phase 1 — real-world intelligence foundation

Phase 1 added deterministic, native-validated world models for two executable domains
without adding any core dependency or LLM call:

* **SQLite subset**: schema validation, row slots, uniqueness/FK/CHECK invariants,
  insert/delete/update, 40 tasks.
* **Git**: two real worktrees, modify/revert/commit/merge, protected-file policy,
  40 tasks.
* **Fidelity loop**: predict with the Rust engine, execute in SQLite/Git, compare
  projected state; 2,935/2,935 compared transitions matched on the declared subset.
* **Conservative UNKNOWN**: triggers and unsupported operations never verify SAFE.
* **Action learning experiment**: simple differencing achieved only 91.4% success
  accuracy (12 false successes); deterministic importers were 100%. The learner is
  **not retained** in the product.

Try it:

```bash
$B benchspec reports/phase1/raw/sqlite_specs/sqlite_insert_dept_0.json \
   --action 'update_emp_salary(e0,200)'
python3 scripts/sqlite_world.py     # 40 tasks + native fidelity
python3 scripts/git_world.py        # 40 tasks + native fidelity
python3 scripts/adversarial_world.py
```

Full evidence: `reports/phase1/FINAL_PHASE1_VERDICT.md`, `SQLITE_QUALIFICATION.md`,
`GIT_QUALIFICATION.md`, `REAL_WORLD_FIDELITY.md`, `COMPUTATIONAL_OPTIMIZATION.md`.

## Phase 2 — decision intelligence and real agents

The Rust core was frozen (0 changes, 0 binary growth, 0 new dependencies). Phase 2 added
optional Python tooling and an honest evaluation:

* **State freshness**: relevant-state fingerprints (SQLite schema/rows/FK/policy; Git
  refs/index/worktree/policy), drift classification, and selective relevance.
  Relevant drift detected **11/11**, missed 0, unrelated invalidations 0.
* **Verification receipts**: engine/model/state/action/policy/scope-bound receipts with
  a self-digest (local integrity, not authentication) and guarded execution.
  Stale/tampered/wrong-action/wrong-state receipts were refused (**5/5**).
  SQLite guarding is atomic per connection (`BEGIN IMMEDIATE`); Git is non-atomic and
  the race is documented.
* **Real-agent benchmark**: 19 tasks against real SQLite/Git with a local
  Qwen2.5-0.5B-Instruct.
  * A native **8/19**, B native guardrails **7/19**, C SafeDecisions verifier **8/19**,
    D verifier+advisor **8/19**, F deterministic planner **16/19**.
  * Verifier: **44% fewer native operations**, same success, +4% tokens.
  * Advisor: +43% tokens, no success gain (not recommended).
  * Planner: 0 tokens, 60% fewer native ops, ~1000× faster than model conditions.
  * **No false SAFE; 0 unsafe executions; 0 missed relevant drift.**
* **Conclusion**: the verifier reduces waste and the planner dominates the weak model,
  but this Phase did **not** demonstrate improved agent success from simulation. The
  advisor and per-action guards are rejected.

Try it (agent harness is ~30 min CPU):

```bash
python3 scripts/drift_qualification.py
python3 scripts/fidelity_router.py
python3 scripts/abstraction_profile.py
HF_HOME=/mnt/c/Users/yashs/.cache/huggingface HF_HUB_OFFLINE=1 \
  SAFEDECISIONS_BIN=$HOME/sd-target/release/safedecisions \
  python3 scripts/agent_bench.py
```

Full evidence: `reports/phase2/FINAL_PHASE2_VERDICT.md`, `STATE_FRESHNESS.md`,
`DRIFT_QUALIFICATION.md`, `VERIFICATION_RECEIPTS.md`, `REAL_AGENT_BENCHMARK.md`.

## Repository layout

```text
src/                 Rust engine (no Python/SQLite/Git/network dependency)
examples/            runnable Graph IR models
tasks/               100 generated graph tasks
tests/               36 tests incl. 900k differential, COW, search, verification
scripts/             optional importers, native benchmarks, measurement scripts
reports/             milestone reports + raw JSON evidence
reports/phase1/      Phase 1 reports and raw measurements
```

## Honest limitations

* The IR supports **one entity axis per variable**; relational domains are encoded
  with row slots and integer references (works here; uniqueness is O(n²)).
* Global **real/min/max** aggregates remain O(n); only exact integer sum/count are
  incrementally maintained.
* Real-world support is **two narrow, declared subsets** (one SQLite schema pattern,
  one Git shape). No arbitrary DDL/config import, no Kubernetes/Terraform/OpenAPI/IAM.
* **Drift/receipts/guards are optional Python**, not linked into the engine. SQLite
  guarding is atomic for one connection; **Git is not atomic** and retains a
  check-to-use race. Guard cost (0.33 ms SQLite, 32 ms Git) is too high per cheap
  action, so guards belong only before high-consequence operations.
* **The 0.5B local agent did not improve task success** with simulation. The
  deterministic planner (no LLM) solved 16/19 vs 8/19 for the model conditions; the
  verifier reduced native attempts 44% but added 4% tokens. A stronger local agent is
  required before claiming agent decision improvement.
* The real-agent suite has only **19 tasks** (one model, one harness); it is not a
  broad industrial benchmark.
* Action-model learning is **not retained** (dominated by deterministic extraction).
* No LLM-assisted compiler and no Gymnasium/Python RL binding.
* A `SAFE` verdict is relative to the declared model, horizon, and scope. It is not a
  proof about the real world.

## License

MIT. Upstream research repositories were inspected read-only and remain under their
own licenses; they are not vendored into this repository.

---

## Latest experiment results (Phase 56–58): Qwen2.5-0.5B + CheapRL / SafeDecisions

This repository now includes the full AutumnBench planning work and the first real Qwen training pilot.

### AutumnBench planning, latest frozen results
- Planning: **2/20 public tasks** (`BY4YK`, `DAFD7`) with the validated greedy + DAFD7 hidden-contact fallback solver.
- Masked-frame prediction (frozen): **−1/20** (19 abstentions, 1 wrong).
- Change detection (frozen Phase 42 V1): **−4/20** (16 abstentions/zero, 4 wrong); always-abstain control is **0/20** and is better than V1.
- Combined latest frozen-family estimate: **−3/60 raw** (original audit baseline was −21/60). Full 129-task suite is unavailable: 69 tasks are not publicly accessible.
- Target 80% on public 60 is **48 raw points**; current system is far from it. See `reports/phase30..phase55` for every planning, confusion, Click/contact, hidden-state, and simulator audit.

### Qwen/CheapRL experiment (Phase 56–58)
- Model pinned: `Qwen/Qwen2.5-0.5B-Instruct` revision `7ae557604adf67be50417f59c2c2f167def9a775`; local Apple M5 16GB, MPS, torch 2.16/transformers 5.27/TRL 1.20.
- Starting Qwen on official Autumn planning pilot: **0/3** goals (`reports/phase56-qwen-cheaprl-comparison/baseline_A.json`).
- Existing Phase 33 CheapRL real-model LoRA GRPO reference on its code-option benchmark: **10/30 → 4/30** after 2 updates (negative; `phase33-simtransfer/cheaprl/results/real_training.json`).
- Shared official-Autumn adapter implemented (`phase57/adapter.py`): scripted compact plan `g,r,d` parses and reaches official goal in **3 turns**; compact action codes are ≤2 tokens, including all boundary clicks (`phase58/grammar.py`).
- Phase 57 unconstrained 16×4 signal: only **11/64 valid actions**, 1/64 success, **1/16 mixed-reward groups** (15/16 zero variance).
- Phase 58 trie-constrained generation: **64/64 valid actions (100%)**, but **0/64 official successes** (ordinary: 1/64 among 11 valid; uniform legal control: 1/64). All 16 constrained groups had equal rewards, so no nonzero GRPO advantage batch existed and no TRL-vs-CheapRL update/checkpoint comparison is claimed.
- Status: grammar/interface fix proven; Qwen learning on official Autumn remains **unproven**. Detailed audit and next experiment: `reports/phase56-qwen-cheaprl-comparison/`, `reports/phase57-autumn-shared-adapter/`, `reports/phase58-legal-action-rl/`.
