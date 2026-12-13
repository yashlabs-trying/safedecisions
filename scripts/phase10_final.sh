#!/usr/bin/env bash
# WSL, from repository root. Use an empty result directory for a new binary.
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
: "${FD_ROOT:?point FD_ROOT at the pinned Downward checkout}"
export CARGO_TARGET_DIR=${CARGO_TARGET_DIR:-$(mktemp -d)}
export SERIES="$PWD/reports/phase10/raw/final"
T="$PWD/target/p10"
export SD_BIN="$T/final"
mkdir -p "$T" "$SERIES"
cp reports/phase9/confirmation.json "$SERIES/../confirmation.json"
cargo build --offline --locked --release --bins --examples -j 3 >"$SERIES/build.txt" 2>&1
for exe in safedecisions examples/kernel examples/reuse examples/trajectory examples/episodes; do
  name=${exe##*/}
  if [ "$name" = safedecisions ]; then name=final; fi
  if [ "$name" = episodes ]; then name=episodes-final; fi
  cmp -s "$CARGO_TARGET_DIR/release/$exe" "$T/$name" || cp "$CARGO_TARGET_DIR/release/$exe" "$T/$name"
done
if [ -s "$SERIES/binary.sha256" ]; then
  sha256sum -c "$SERIES/binary.sha256"
else
  sha256sum "$SD_BIN" >"$SERIES/binary.sha256"
fi
cargo test --release --offline --locked -j 3 >"$SERIES/tests.txt" 2>&1
python3 scripts/phase10.py reuse health bridge
python3 scripts/phase10_search.py target/p9/rc "$SD_BIN" >"$SERIES/search.jsonl"
(ulimit -v 1600000; /usr/bin/time -v -o "$SERIES/kernel-time.txt" timeout 900 "$T/kernel" >"$SERIES/kernel.jsonl")
python3 scripts/phase10.py profile
python3 scripts/phase9.py security isolation stress limits controls engineering confirmation history fidelity drift
python3 scripts/phase10.py economics
python3 scripts/phase10_beliefs.py
python3 scripts/phase9.py recovery industry solver
