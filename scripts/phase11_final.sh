#!/usr/bin/env bash
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export SERIES="$PWD/reports/phase11/raw/F"
export SD_BIN="$PWD/target/p11/final"
mkdir -p "$SERIES" target/p11
cargo build --locked --offline --release --bin safedecisions --example trajectory -j 3 >"$SERIES/build.log" 2>&1
cp "$CARGO_TARGET_DIR/release/safedecisions" "$SD_BIN"
sha256sum target/p11/final >"$SERIES/final.sha256"
python3 scripts/phase11_batch.py "$CARGO_TARGET_DIR/release/examples/trajectory" >"$SERIES/batch.jsonl"
python3 scripts/phase11_prepare.py "$SD_BIN" compare >"$SERIES/prepare.jsonl"
python3 scripts/phase10_search.py target/p9/rc "$SD_BIN" >"$SERIES/search.jsonl"
python3 scripts/phase9.py fidelity >"$SERIES/fidelity.txt" 2>&1 &
replay=$!
cargo test --offline --locked --release --tests -j 3 >"$SERIES/tests.txt" 2>&1
wait "$replay"
python3 scripts/phase11_check.py
