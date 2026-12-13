#!/usr/bin/env bash
set -euo pipefail
P="$PWD/reports/phase12/raw/control"
mkdir -p "$P"
# Negative control. The experimental Python learner is never on this Rust path.
sha256sum -c reports/phase11/raw/variants.sha256
for i in 0 1 2 3 4; do
 order='before after'
 if (( i%2 )); then order='after before'; fi
 for mode in $order; do
   for workers in 1 2; do
     file="$P/$mode-$i-$workers"
     /usr/bin/time -v -o "$file.time" timeout 120 target/p11/F-sustain11 "$workers" >"$file.jsonl"
   done
 done
done
