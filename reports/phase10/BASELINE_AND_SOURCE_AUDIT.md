# Scope and reproduction

Base c721339a9bd54ba34def5eee175cc1778dfe4193 on phase9/final-qualification. The clone target/phase10-reference was made with git clone --no-hardlinks -b phase9/final-qualification --single-branch . target/phase10-reference. No change to earlier reports. The prior release at target/p9/rc matched the recorded SHA-256 7b11511ceaac3f1a30400f59557440898563d63c412fffa96433235e4b95faf5. WSL Linux, i5-1155G7 laptop, Rust 1.100.1, locked offline crates, opt-level 3, thin LTO, one codegen unit. See raw/host.txt and ../phase9/baseline/host.txt. No Windows-native qualification.

## Audit trail

| Source | Decision |
|---|---|
| src/ir.rs, value.rs, expr.rs | Preserve strict Graph IR, mixed numeric checks, ordered checked reductions and short circuiting. |
| src/compile.rs, exec.rs | Fix base offsets, ordered overflow, bound dependencies, mixed propagation and reuse existing expression scratch. |
| src/state.rs | Keep hash and collision-safe equality, adapt chunk width by state size. |
| src/search.rs, assign.rs | Preserve cost/depth dominance and matching. Add conservative UCS relevance. |
| src/verify.rs | Retain replay, fix bounded cumulative reward and incomplete comparisons. |
| src/main.rs, lib.rs, compact.rs, session.rs | Separate unit matching command and direct session API. No shared persistent cache. |
| scripts/phase8_world.py, phase8_run.py | Reuse typed disposable fixtures and independent consumers. |
| scripts/phase8_compare.py, phase8_scale.py | Reuse frozen seeds, snapshot method, graph generators and replay. |
| scripts/phase9_client.py, phase9.py | Retain supervised boundary and regression runner. C01 and R01 remain partial. |

Phase 8 selective grounding reduced compilation while leaving construction and decode costs. Phase 8B and Phase 9 already had shared guards, iterative graph traversal, local recomputation, controlled recovery and finite resource probes. Their limited negative suites missed the aggregate defect. See CORRECTNESS_FINDINGS.md. No prior assurance is upgraded silently.

## Reproduction

In a fresh checkout use Bash in WSL and a trusted offline toolchain. Install the optional Python dependencies pinned in ../phase9/raw/dependencies.json. The prior executable must be built from the unchanged base and checked against the hash above. Use a fresh copy of the output directory to repeat from zero. Keyed rows resume by skipping already-recorded tasks. Tests and kernel sweeps overwrite their own transcripts. Keep one heavyweight workload running at a time.

```bash
set -eo pipefail
export FD_ROOT=/mnt/c/Users/yashs/safedecisions/upstream/downward
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export CARGO_TARGET_DIR=$(mktemp -d)
mkdir -p target/p9 target/p10
git clone --no-hardlinks -b phase9/final-qualification --single-branch . target/phase10-reference
(cd target/phase10-reference && cargo build --offline --locked --release)
cp "$CARGO_TARGET_DIR/release/safedecisions" target/p9/rc
bash scripts/phase10_final.sh
export SD_BIN=$PWD/target/p10/final SERIES=$PWD/reports/phase10/raw/final
python3 scripts/phase10.py generation
python3 scripts/phase10_warm.py
# Collect both soak logs as described in RESOURCE_AND_RELIABILITY.md before summarizing.
python3 scripts/phase10_summary.py
```

To reproduce the gate-zero failures use tests/phase10.rs from 938946e in a disposable copy of c721339 and run `cargo test --release --offline --locked --test phase10 -- --nocapture`. To run the baseline kernel copy examples/kernel.rs into a separate temporary package containing the original Cargo files and src and run `cargo run --release --locked --offline --example kernel`. The sensitivity study is `cargo run --release --locked --offline --example chunks`. Soak commands are in RESOURCE_AND_RELIABILITY.md. scripts/phase10_summary.py generates metrics and SHA256SUMS after workloads stop. Input and witness hashes are also recorded inside integration.jsonl.

raw/ contains gate-zero, intermediate and preliminary evidence. raw/final/ takes precedence for final results. The preliminary candidate preceded the rollout correction, chunk width adjustment and executor output scratch reuse. Its measurements describe a bundle. The first attempt to copy over a running soak executable failed and the script now separates the files. One regression input required spaces around subtraction because hyphens are legal identifier characters. Both transcripts are retained.

SHA256SUMS uses LF-normalized bytes as stored in Git. Use an LF checkout for sha256sum -c. The summary expects the archived preliminary soak as well as the final samples. The final binary SHA-256 is 9704bdc6abfeb190abdba6eeda7354a58c42063291e8ae29276405247c918e38. binary.sha256 contains the original absolute path, so use an empty final directory on a new host. Run generation and warm after the main suite. Startup measures the process usage path with exit 2, twenty alternating repeats. The trajectory bridge took median 50.50, 48.82 and 65.06 ms for one, four and 64 alternatives including startup and independent replay. All five invalid batches withheld rewards.

## Footprint

Rust src 7,002 → 7,382 physical lines. The new optional trajectory example adds another 120 Rust lines outside src. Six Python files staged in Phase 9 remain unchanged at 1,033 lines. New Python scripts are qualification code. No mandatory crate or Python runtime added to the native CLI. Two direct Rust dependencies and eleven total locked external packages. The native executable grew from 1,540,264 to 1,598,792 bytes. The separate batch executable is 1,096,952 bytes. No daemon. No model, GPU, cloud, publication or training workload.
