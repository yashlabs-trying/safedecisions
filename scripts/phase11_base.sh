#!/usr/bin/env bash
set -euo pipefail
P="$PWD/reports/phase11/raw/A"
mkdir -p "$P"
R="$PWD/target/phase11-reference"
test "$(git -C "$R" rev-parse HEAD)" = 27c6ad84e1bac3083d5a412c949aa79f88930773
python3 scripts/phase11_prepare.py target/p10/final >"$P/prepare.jsonl"
(cd "$R" && cargo test --offline --locked --release -j 3) >"$P/tests.txt" 2>&1
# Only change stop condition and sleep interval in the benchmark harness.
D=$(mktemp -d)
cp -r "$R"/{Cargo.toml,Cargo.lock,src} "$D/"
mkdir -p "$D"/{examples,tasks}
cp "$R/tasks/health_00.json" "$D/tasks/"
sed -e 's/start.elapsed().as_secs() >= seconds/batch >= 5401/g' -e 's/from_secs(1).saturating_sub/from_millis(10).saturating_sub/' "$R/examples/episodes.rs" >"$D/examples/paced.rs"
cd "$D"
cargo build --release --offline --locked --example paced -j 3
export TMPDIR=$(mktemp -d)
/usr/bin/time -v -o "$P/episodes.time" timeout 200 "$CARGO_TARGET_DIR/release/examples/paced" 180 >"$P/episodes.jsonl"
rmdir "$TMPDIR"
