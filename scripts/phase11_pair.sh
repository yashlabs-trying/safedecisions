#!/usr/bin/env bash
# Rerun the two end points after all builds have finished.
set -euo pipefail
ulimit -v 1500000
T="$PWD/target/p11"
P="$PWD/reports/phase11/raw"
for label in A F; do
  mkdir -p "$P/$label/isolated"
  /usr/bin/time -v -o "$P/$label/isolated/profile.time" timeout 240 "$T/$label-profile11" >"$P/$label/isolated/profile.jsonl"
done
for workers in 1 2; do
  order="A F"
  if [[ $workers == 2 ]]; then order="F A"; fi
  for label in $order; do
    /usr/bin/time -v -o "$P/$label/isolated/sustain$workers.time" timeout 300 "$T/$label-sustain11" "$workers" >"$P/$label/isolated/sustain$workers.jsonl"
  done
done
