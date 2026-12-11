#!/usr/bin/env bash
set -uo pipefail
export PATH=$HOME/.cargo/bin:$PATH
BASE=/mnt/c/Users/yashs/safedecisions-baseline
NEW=/mnt/c/Users/yashs/safedecisions
cd "$BASE"
CARGO_TARGET_DIR=$HOME/base-target cargo build --release --quiet 2>&1 | tail -1
cd "$NEW"
CARGO_TARGET_DIR=$HOME/sd-target cargo build --release --quiet 2>&1 | tail -1
BB=$HOME/base-target/release/safedecisions
NB=$HOME/sd-target/release/safedecisions
mkdir -p reports/phase1/raw
for i in 1 2 3; do
  $BB bench --sizes 100,1000,10000 --batch 1,100 --reps 10 > "reports/phase1/raw/ab_base_$i.json" 2>/dev/null
  $NB bench --sizes 100,1000,10000 --batch 1,100 --reps 10 > "reports/phase1/raw/ab_new_$i.json" 2>/dev/null
  echo "round $i done"
done
python3 - <<'PY'
import json, statistics
base=[json.load(open(f"reports/phase1/raw/ab_base_{i}.json")) for i in (1,2,3)]
new=[json.load(open(f"reports/phase1/raw/ab_new_{i}.json")) for i in (1,2,3)]
for mode in ("local","global"):
    print("==",mode)
    for i in range(len(base[0][mode])):
        b=base[0][mode][i]
        bt=[r[mode][i]["inc_ms_per_step"] for r in base]
        nt=[r[mode][i]["inc_ms_per_step"] for r in new]
        print(f"n={b['n_entities']:>6} batch={b['batch']:>3} "
              f"base_us={statistics.median(bt)*1000:7.1f} new_us={statistics.median(nt)*1000:7.1f} "
              f"base_tps={1000/(statistics.median(bt)):9.0f} new_tps={1000/(statistics.median(nt)):9.0f} "
              f"x={statistics.median(bt)/statistics.median(nt):5.2f}")
PY
