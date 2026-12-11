#!/usr/bin/env bash
set -uo pipefail
export PATH=$HOME/.cargo/bin:$PATH
BB=$HOME/base-target/release/safedecisions
NB=$HOME/sd-target/release/safedecisions
cd /mnt/c/Users/yashs/safedecisions
for i in 1 2 3 4 5; do
  $BB bench --sizes 100 --batch 1,10,100 --reps 50 > "reports/phase1/raw/f100_base_$i.json" 2>/dev/null
  $NB bench --sizes 100 --batch 1,10,100 --reps 50 > "reports/phase1/raw/f100_new_$i.json" 2>/dev/null
done
python3 - <<'PY'
import json, statistics
b=[json.load(open(f"reports/phase1/raw/f100_base_{i}.json")) for i in (1,2,3,4,5)]
n=[json.load(open(f"reports/phase1/raw/f100_new_{i}.json")) for i in (1,2,3,4,5)]
for mode in ("local","global","global_int"):
    if mode not in b[0]:
        continue
    print("==",mode)
    for k in range(len(b[0][mode])):
        bt=[r[mode][k]["inc_ms_per_step"] for r in b] if mode!="global_int" else None
        nt=[r[mode][k]["inc_ms_per_step"] for r in n]
        if bt:
            print(f"b={b[0][mode][k]['batch']} base_us={statistics.median(bt)*1000:6.2f} "
                  f"new_us={statistics.median(nt)*1000:6.2f} x={statistics.median(bt)/statistics.median(nt):5.2f} "
                  f"base_range=({min(bt)*1000:.2f},{max(bt)*1000:.2f}) new_range=({min(nt)*1000:.2f},{max(nt)*1000:.2f})")
        else:
            print(f"b={b[0][mode][k]['batch']} new_us={statistics.median(nt)*1000:6.2f}")
PY
