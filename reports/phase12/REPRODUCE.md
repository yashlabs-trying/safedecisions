# Reproduction and artifacts

Run in a disposable copy with a fresh reports/phase12/raw directory. The Phase 11 branch remains at bdcb0d38477ffb9891f30af1ea93fe3a4632781c. Use the original release executables in target/p11, or reconstruct them using [the previous build recipe](../phase11/REPRODUCE.md) at that commit. The baseline driver checks the original hashes before measuring. Rust rebuilds in a different path or toolchain can differ. Verify the source revision and record any new binary hashes separately. The original host details are in raw/baseline.log.

The local inference artifacts are optional and excluded from Git. Download the [Qwen quantization](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf) as target/p12/qwen.gguf and the [llama.cpp b13171 Ubuntu x64 release](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) archive llama-b13171-bin-ubuntu-x64.tar.gz as target/p12/runtime.tgz. The script checks both SHA-256 digests, uses CPU only and binds an ephemeral loopback port. Use a private trusted machine. No API key is passed. Do not expose the server to other users.

```bash
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export CARGO_TARGET_DIR=$(mktemp -d)
mkdir -p target/p12 reports/phase12/raw
P="$PWD/reports/phase12/raw"
bash scripts/phase12_baseline.sh >"$P/baseline.log" 2>&1
cargo build --offline --locked --release --example adaptive12 -j 2
cp "$CARGO_TARGET_DIR/release/examples/adaptive12" target/p12/native
(cd experimental/phase12 && python3 -m unittest -v test_phase12)
bash scripts/phase12_model.sh rules
(cd experimental/phase12 && python3 symbolic_control.py && python3 evaluate.py && python3 accounting.py)
bash scripts/phase12_model.sh agent
(cd experimental/phase12 && python3 agent_summary.py)
bash scripts/phase12_control.sh
```

For the historical blind scores use the discovery implementation from 8bce713 in an isolated checkout, including for the agent study. For the repaired audit use the final source with those original results and run `python3 recheck.py` followed by `python3 repeat_cost.py` from experimental/phase12. Running the entire recipe on the final version instead intentionally changes the verification labels and repair behavior. Do not combine the two result sets. The measured run pipelined completed local proposals to the evaluator, which waited for each schema's hypotheses. Use the serial recipe for simpler repetition. Inference timing can vary significantly with filesystem placement, memory pressure and host scheduling. The initial learner experiments used the ordinary guarded grammar. The optional conditional family and aggregate guard test were subsequently added without changing the hypothesis sets for the 24 inputs.

raw/public.jsonl stores public inputs, priors.jsonl the per-action proposals, proposals.jsonl the local inference ledger and results.jsonl the checkpointed curves, holdout results, challenge logs and model revisions. The SQLite store in target/p12 is local and regenerable. Keep it with its matching results during a resume. To rebuild without another model run, copy public.jsonl, priors.jsonl, proposals.jsonl to a clean results directory and rerun symbolic_control, evaluate and accounting with a fresh store. Agent calls are separately checkpointed by prompt, mode, model and trial. A clean run is required after changing a fixture, protocol or model. No weights, compiled executables, device credentials or database files belong in the evidence commit.

The scripts bound inference calls, deterministic probes and runtime. For the full sequence use an outer ten-hour job deadline. Checkpoint boundaries are complete prompts and complete environments. A process killed during a request may need to repeat that request. No external billable calls are made.
