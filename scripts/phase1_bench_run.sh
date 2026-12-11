#!/usr/bin/env bash
set -uo pipefail
cd /mnt/c/Users/yashs/safedecisions
OUT=${1:-reports/phase1/raw/opt_bench.json}
export PATH=$HOME/.cargo/bin:$PATH CARGO_TARGET_DIR=$HOME/sd-target
cargo build --release --quiet 2>&1 | tail -1
B=$HOME/sd-target/release/safedecisions
$B bench --sizes 100,1000,10000 --batch 1,10,100 --reps 5 > "$OUT" 2>/dev/null
echo "wrote $OUT"
