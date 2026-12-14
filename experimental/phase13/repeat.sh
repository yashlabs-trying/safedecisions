#!/bin/bash
set -euo pipefail
P=$PWD/reports/phase13/raw
D=$(mktemp -d)
mkdir -p "$D/target/p12" "$D/reports/phase12/raw" "$D/experimental"
cp -r experimental/phase12 "$D/experimental/"
cp target/p12/native "$D/target/p12/"
cp reports/phase12/raw/results.jsonl "$D/reports/phase12/raw/"
(cd "$D/experimental/phase12"; python3 recheck.py; python3 repeat_cost.py)
cp "$D/reports/phase12/raw/repeat_cost.json" "$P/repeat12.json"
cp "$D/reports/phase12/raw/posthoc.json" "$P/posthoc12.json"
