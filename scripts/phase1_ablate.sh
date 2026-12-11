#!/usr/bin/env bash
set -uo pipefail
cd /mnt/c/Users/yashs/safedecisions
export PATH=$HOME/.cargo/bin:$PATH CARGO_TARGET_DIR=$HOME/sd-target
cargo build --release --quiet 2>&1 | tail -2
B=$HOME/sd-target/release/safedecisions
$B ablate --sizes 1000,10000 --batch 1,100 --reps 10 > reports/phase1/raw/ablation.json 2>/dev/null
python3 - <<'PY'
import json
rows=json.load(open("reports/phase1/raw/ablation.json"))["ablation"]
for r in rows:
    print(f"n={r['n_entities']:>5} b={r['batch']:>3} global={r['global']!s:5} "
          f"ref={r['ref_ms_per_step']*1000:7.1f}us "
          + " ".join(f"{k}={r[k]['ms_per_step']*1000:7.1f}" for k in ("all","no_adaptive","no_direct","neither")))
PY
