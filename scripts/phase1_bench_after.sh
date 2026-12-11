#!/usr/bin/env bash
set -uo pipefail
cd /mnt/c/Users/yashs/safedecisions
export PATH=$HOME/.cargo/bin:$PATH CARGO_TARGET_DIR=$HOME/sd-target
cargo build --release --quiet 2>&1 | tail -2
B=$HOME/sd-target/release/safedecisions
$B bench --sizes 100,1000,10000 --batch 1,10,100 --reps 5 > reports/phase1/raw/opt1_bench.json 2>/dev/null
python3 - <<'PY'
import json
b=json.load(open("reports/phase1/raw/baseline_bench_v2.json"))
a=json.load(open("reports/phase1/raw/opt1_bench.json"))
for mode in ("local","global","global_int"):
    print("==",mode)
    for rb,ra in zip(b[mode],a[mode]):
        print(f"n={ra['n_entities']:>6} batch={ra['batch']:>3} "
              f"base={rb['inc_ms_per_step']*1000:8.1f}us opt={ra['inc_ms_per_step']*1000:8.1f}us "
              f"base_tps={rb['inc_transitions_per_sec']:10.0f} opt_tps={ra['inc_transitions_per_sec']:10.0f} "
              f"x={ra['inc_transitions_per_sec']/max(rb['inc_transitions_per_sec'],1e-9):6.2f}")
PY
