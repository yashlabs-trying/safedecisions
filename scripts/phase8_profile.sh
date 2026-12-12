#!/usr/bin/env bash
set -eu
# Run from the repository root with a frozen Phase 7 executable as $1.
export CARGO_TARGET_DIR="$(mktemp -d)"
out="$PWD/reports/phase8/raw"
tmp="$CARGO_TARGET_DIR"
cargo build --offline --locked --release --example phase8_profile
PYTHONPATH=scripts python3 - "$tmp" <<'PY'
import sys, json
from phase8_scale import build,p
for n in [50,500]:
    with open(f"{sys.argv[1]}/{n}.json","w") as f:
        json.dump(p.spec_for(build(n,True)),f,indent=2)
PY
"$tmp/release/examples/phase8_profile" "$tmp/500.json" > "$out/paired.jsonl"
for version in phase7 phase8; do
    bin="$1"
    if [ "$version" = phase8 ]; then bin="$2"; fi
    cp "$bin" "$tmp/$version"
    gprofng collect app -o "$tmp/$version.er" -H on "$tmp/$version" plan "$tmp/50.json" >/dev/null
    gprofng display text -limit 35 -metrics i+heapallocbytes:i+heapalloccnt:name -sort i+heapalloccnt -functions "$tmp/$version.er" > "$out/heap_$version.txt"
    gprofng collect app -o "$tmp/cpu$version.er" -p hi "$tmp/$version" plan "$tmp/500.json" >/dev/null
    gprofng display text -limit 35 -functions "$tmp/cpu$version.er" > "$out/cpu_$version.txt"
done
