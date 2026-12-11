#!/usr/bin/env bash
set -uo pipefail
cd /mnt/c/Users/yashs/safedecisions
B=$HOME/sd-target/release/safedecisions
echo "binary_bytes=$(stat -c %s "$B")"
grep -E "Maximum resident|Elapsed" reports/phase1/raw/baseline_bench_time.txt || true
python3 scripts/summarize.py
