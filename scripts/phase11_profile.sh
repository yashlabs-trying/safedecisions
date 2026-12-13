#!/usr/bin/env bash
# Build a disposable ablation package without changing the frozen checkout.
set -euo pipefail
label=${1:?A B C D E F or G}
T="$PWD/target/p11"
mkdir -p "$T"
R="$PWD/target/phase11-reference"
P="$PWD/reports/phase11/raw/$label"
mkdir -p "$P"
D=$(mktemp -d)
cp -r "$R"/{Cargo.toml,Cargo.lock,src} "$D/"
mkdir "$D/examples"
cp examples/profile11.rs "$D/examples/"
case "$label" in
 A) ;;
 B) for f in exec compile session; do git show "c078e13:src/$f.rs" >"$D/src/$f.rs"; done;;
 C) git show bd94327:src/state.rs >"$D/src/state.rs";;
 D) sed -e '/scopes:/d' -e 's/from_verified(\&self.current, action, \&self.ctx.scopes)/step(\&self.current, action)/' src/session.rs >"$D/src/session.rs";;
 E) sed -i -e 's/Arc<Vec<Value>>/Arc<[Value]>/g' -e 's/Arc::new(values\[i\.\.end\].to_vec())/Arc::from(\&values[i..end])/' -e 's/\*const Vec<Value>/\*const [Value]/' -e 's/c.capacity()/c.len()/' "$D/src/state.rs";;
 F|G) cp src/*.rs "$D/src/";;
 *) exit 2;;
esac
if [[ $label == D || $label == F || $label == G ]]; then
  sed -i '/let mut prev = None;/a\        s.set_replay_cache(true);' "$D/examples/profile11.rs"
  sed -i 's/"consecutive_duplicates":duplicates/"consecutive_duplicates":duplicates,"counts":s.replay_counts()/' "$D/examples/profile11.rs"
  if [[ $label == G ]]; then
    sed -i '/s.reset().unwrap();/a\            s.set_replay_cache(true);' "$D/examples/profile11.rs"
  fi
fi
cd "$D"
touch src/lib.rs examples/profile11.rs
cargo build --locked --offline --release --example profile11 -j 2
cp "$CARGO_TARGET_DIR/release/examples/profile11" "$T/$label-profile11"
ulimit -v 1500000
/usr/bin/time -v -o "$P/profile.time" timeout 240 "$T/$label-profile11" >"$P/profile.jsonl"
