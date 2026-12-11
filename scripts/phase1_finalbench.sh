#!/usr/bin/env bash
set -uo pipefail
cd /mnt/c/Users/yashs/safedecisions
export PATH=$HOME/.cargo/bin:$PATH CARGO_TARGET_DIR=$HOME/sd-target
B=$HOME/sd-target/release/safedecisions
$B bench --sizes 100,1000,10000 --batch 1,10,100 --reps 10 > reports/phase1/raw/final_bench.json 2>/dev/null
$B tasks --dir tasks --budget 20000 > reports/phase1/raw/final_tasks.json 2>/dev/null
/usr/bin/time -v $B bench --sizes 10000 --batch 1 --reps 5 > /dev/null 2> reports/phase1/raw/final_rss.txt
python3 - <<'PY'
import json
b=json.load(open("reports/phase1/raw/baseline_bench_v2.json"))
a=json.load(open("reports/phase1/raw/final_bench.json"))
for mode in ("local","global","global_int"):
    print("==",mode)
    for rb,ra in zip(b[mode],a[mode]):
        print(f"n={ra['n_entities']:>6} b={ra['batch']:>3} "
              f"base={rb['inc_ms_per_step']*1000:7.1f}us final={ra['inc_ms_per_step']*1000:7.1f}us "
              f"tps={ra['inc_transitions_per_sec']:10.0f} x={ra['inc_transitions_per_sec']/max(rb['inc_transitions_per_sec'],1e-9):6.2f}")
d=json.load(open("reports/phase1/raw/final_tasks.json"))
print("TASKS",{k:d[k] for k in ["planned","verified_safe","false_safe_observed","no_plan_complete"]})
PY
grep -E "Maximum resident|Elapsed" reports/phase1/raw/final_rss.txt || true
echo "binary_bytes=$(stat -c %s "$B")"
