#!/usr/bin/env bash
set -uo pipefail
cd /mnt/c/Users/yashs/safedecisions
export PATH=$HOME/.cargo/bin:$PATH CARGO_TARGET_DIR=$HOME/sd-target
cargo build --release --quiet 2>&1 | tail -2
B=$HOME/sd-target/release/safedecisions
$B bench --sizes 100,1000,10000 --batch 1,10,100 --reps 5 > reports/phase1/raw/baseline_bench_v2.json 2>/dev/null
python3 - <<'PY'
import json
d=json.load(open("reports/phase1/raw/baseline_bench_v2.json"))
for mode in ("local","global","global_int"):
    print("==",mode)
    for r in d[mode]:
        print(r["n_entities"],r["batch"],round(r["speedup"],2),round(r["inc_transitions_per_sec"],0),round(r["inc_ms_per_step"]*1000,1))
PY
