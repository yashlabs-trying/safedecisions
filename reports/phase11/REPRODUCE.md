# Local reproduction

Use WSL Bash on a trusted CPU host with the locked Cargo dependencies, git, Python, GNU time and the previous Phase 9 fixture prerequisites installed. See raw/host.txt. Run in a disposable clone with a fresh results directory. Historical runners resume previously checkpointed cases. Preserve the checked-in data in the original repository. The original runs used release optimization, no model inference, and the same laptop. No changes to the frozen source are needed.

Baseline c721339 is used only for the search comparison. Phase 10 is 27c6ad84e1bac3083d5a412c949aa79f88930773. The incremental-only change is c078e13 and the directory change is bd94327. The later session cache is measured both separately and combined. See raw/variants.sha256 and raw/F/final.sha256. Build paths can affect binary hashes.

```bash
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export CARGO_TARGET_DIR=$(mktemp -d)
mkdir -p target/{p9,p10,p11} reports/phase11/raw/A
git clone --no-hardlinks . target/phase11-reference
git -C target/phase11-reference checkout --detach 27c6ad8
git clone --no-hardlinks . target/phase9-search
git -C target/phase9-search checkout --detach c721339
(cd target/phase9-search && cargo build --release --locked --offline --bin safedecisions)
cp "$CARGO_TARGET_DIR/release/safedecisions" target/p9/rc
(cd target/phase11-reference && cargo build --release --locked --offline --bin safedecisions)
cp "$CARGO_TARGET_DIR/release/safedecisions" target/p10/final
export SD_BIN="$PWD/target/p10/final" SERIES="$PWD/reports/phase11/raw/A"
python3 scripts/phase10_search.py target/p9/rc "$SD_BIN" >"$SERIES/search.jsonl"
python3 scripts/phase9.py fidelity >"$SERIES/fidelity.txt" 2>&1
bash scripts/phase11_base.sh
for label in A B C D E F G; do
  bash scripts/phase11_profile.sh "$label"
done
for label in A F; do bash scripts/phase11_sustain.sh "$label"; done
sha256sum target/p11/*-profile11 >reports/phase11/raw/variants.sha256
bash scripts/phase11_pair.sh
bash scripts/phase11_final.sh
```

Run the driver scripts serially. They generate temporary benchmark packages from tracked sources. The only writes to frozen package data happen in disposable copies. Phase 11 base tests were originally launched from the clean source before modifying it. The replay script now explicitly uses the frozen clone for that step. Each isolated stress trace is capped at 300 seconds. The final script overlaps release tests and real replay only after the timed comparisons. Use python3 scripts/phase11_check.py to verify result counts, matching digests, replay statistics and release statuses.

The Phase 10 byte hashes and original action identities are rechecked inside phase11_prepare.py. Its buffered write was extracted into an importable helper after the paired timing. The generated inputs are deterministic. Both benchmark executables use the same profile and sustain sources, with opt-in instrumentation injected into disposable copies by the shell drivers. G forcibly clears the single replay entry on reset. H is the randomized trace within F.

If rebuilding from a Git checkout that preserves LF, run sha256sum -c --quiet reports/phase11/SHA256SUMS to check the original tracked evidence before starting new runs. The manifest covers the code, raw results and tests rather than compiled binaries.
