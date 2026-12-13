#!/usr/bin/env bash
set -euo pipefail
label=$1
T="$PWD/target/p11"
mkdir -p "$T"
P="$PWD/reports/phase11/raw/$label"
mkdir -p "$P"
D=$(mktemp -d)
R="$PWD"
if [[ $label == A ]]; then R="$PWD/target/phase11-reference"; fi
cp -r "$R"/{Cargo.toml,Cargo.lock,src} "$D/"
mkdir "$D/examples"
cp examples/sustain11.rs "$D/examples/"
if [[ $label == F ]]; then
  sed -i '/let r = ReferenceExecutor/i\        s.set_replay_cache(true);' "$D/examples/sustain11.rs"
  sed -i 's/"references":references/"references":references,"cache":s.replay_counts()/' "$D/examples/sustain11.rs"
fi
cd "$D"
cargo build --locked --offline --release --example sustain11 -j 2
cp "$CARGO_TARGET_DIR/release/examples/sustain11" "$T/$label-sustain11"
ulimit -v 1500000
for n in 1 2; do
  /usr/bin/time -v -o "$P/sustain$n.time" timeout 300 "$CARGO_TARGET_DIR/release/examples/sustain11" "$n" >"$P/sustain$n.jsonl"
done
