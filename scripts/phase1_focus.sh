#!/usr/bin/env bash
set -uo pipefail
export PATH=$HOME/.cargo/bin:$PATH
BB=$HOME/base-target/release/safedecisions
NB=$HOME/sd-target/release/safedecisions
cd /mnt/c/Users/yashs/safedecisions
for i in 1 2 3 4 5; do
  $BB bench --sizes 1000,10000 --batch 100 --reps 20 > "reports/phase1/raw/focus_base_$i.json" 2>/dev/null
  $NB bench --sizes 1000,10000 --batch 100 --reps 20 > "reports/phase1/raw/focus_new_$i.json" 2>/dev/null
done
python3 - <<'PY'
import json, statistics
b=[json.load(open(f"reports/phase1/raw/focus_base_{i}.json")) for i in (1,2,3,4,5)]
n=[json.load(open(f"reports/phase1/raw/focus_new_{i}.json")) for i in (1,2,3,4,5)]
for mode in ("local","global"):
    print("==",mode)
    for k in range(len(b[0][mode])):
        bt=[r[mode][k]["inc_ms_per_step"] for r in b]
        nt=[r[mode][k]["inc_ms_per_step"] for r in n]
        print(b[0][mode][k]["n_entities"], "base_us", round(statistics.median(bt)*1000,1),
              "new_us", round(statistics.median(nt)*1000,1),
              "x", round(statistics.median(bt)/statistics.median(nt),2),
              "base_range", (round(min(bt)*1000,1),round(max(bt)*1000,1)),
              "new_range", (round(min(nt)*1000,1),round(max(nt)*1000,1)))
PY
