#!/bin/bash
set -euo pipefail
export CARGO_TARGET_DIR=$(mktemp -d)
mkdir -p target/p15 reports/phase15/raw
cargo build --release --locked --offline --example model15 -j 2 >reports/phase15/raw/build.txt 2>&1
cp "$CARGO_TARGET_DIR/release/examples/model15" target/p15/model15
sha256sum target/p15/model15 >>reports/phase15/raw/build.txt
