#!/bin/bash
set -euo pipefail
P=$PWD/reports/phase13/raw
mkdir -p "$P/core"
export CARGO_TARGET_DIR=$(mktemp -d)
python3 scripts/phase12_verify.py
(cd experimental/phase12 && python3 -m unittest -v test_phase12) >"$P/tests.txt" 2>&1
sed 's@reports/phase12/raw/baseline@reports/phase13/raw/core@' scripts/phase12_baseline.sh | bash
sha256sum target/p10/kernel target/p12/native
/usr/bin/time -v -o "$P/kernel.time" timeout 900 target/p10/kernel >"$P/kernel.jsonl"
