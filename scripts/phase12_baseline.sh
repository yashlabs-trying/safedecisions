#!/usr/bin/env bash
set -euo pipefail
export SERIES="$PWD/reports/phase12/raw/baseline" SD_BIN="$PWD/target/p11/final"
B="$SERIES"
mkdir -p "$B"
sha256sum -c reports/phase11/raw/{variants.sha256,F/final.sha256}
git rev-parse bdcb0d3
uname -sr
lscpu
for version in A F; do
 /usr/bin/time -v -o "$B/$version.time" timeout 180 "target/p11/$version-profile11" >"$B/$version.jsonl"
done
for r in {1..5}; do
 for n in 1 2; do
  /usr/bin/time -v -o "$B/$r-$n.time" timeout 180 target/p11/F-sustain11 "$n" >"$B/$r-$n.jsonl"
 done
done
python3 scripts/phase9.py fidelity >"$B/replay.txt" 2>&1 &
pid=$!
cargo test --release --tests --locked --offline -j 3 >"$B/tests.txt" 2>&1
wait "$pid"
