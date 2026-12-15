# Phase 20 Reproduction Commands

Run from the Phase 20 worktree root:

```bash
cd /Users/harshvardhansinghshekhawat/phase20-adversarial

# Confirm frozen implementation and branch state
git rev-parse HEAD
# expected: 973375030d9c8603d80e5d0bfcfb5b7e0278bed0

# Verify mechanism/benchmark files still match freeze.json
python3 - <<'PY'
import json, hashlib
from pathlib import Path
f = json.load(open('reports/phase20-experiment/raw/freeze.json'))
for p, h in f['files_sha256'].items():
    assert hashlib.sha256(Path(p).read_bytes()).hexdigest() == h, p
print('freeze hashes OK')
PY

# Full 384-run benchmark: 24 envs x 4 configs x 4 budgets
python3 -m phase20.run_experiment \
  --budgets 10,25,50,100 \
  --configs A,B,C,D \
  --splits dev,holdout \
  --seed 2026 \
  --out reports/phase20-experiment/raw/phase20_results.json

# Quick smoke (fresh dev subset, 1 budget; writes elsewhere so raw evidence is untouched)
python3 -m phase20.run_experiment \
  --ids p20_fam_dev_counter,p20_hid_dev_counter \
  --budgets 10 --configs A,B,C,D --splits dev \
  --out /tmp/phase20_smoke.json

# Syntax check
python3 -m py_compile phase20/*.py
```

## Recorded run

- Full run command above produced **384 records** in **205.6 s** wall on the recorded host (Python platform in `raw/phase20_results.json`), within the 45-minute cap.
- Frozen code/benchmark commit: `9733750` (baseline `c80d505`, Phase 19 audit `5704101`).
- Freeze was committed before any held-out run; `raw/freeze.json` records file hashes and counts (24 envs, 12 dev, 12 held-out).
- No production files were changed. `git status --short` after the final commit should be clean.

## Evidence layout

- `raw/phase20_results.json`: every run's config, budget, env, split, category, learned rules, rule statuses, contradictions, probe log, held-out resync metrics, strict open-loop horizons, cost/counters, CPU/memory.
- `raw/phase20_summaries.json`: aggregates by overall/split/config/budget/category.
- `raw/freeze.json`: freeze provenance.
- `traces/*.json`: compact failure/success trace extracts.
- `phase20/benchmark_manifest.json`: 24-env manifest (12 dev, 12 held-out).

## Cost accounting notes

- Discovery budgets are identical action caps (10/25/50/100 `execute()` calls), not wall-time/token budgets.
- Evaluation verification is separate and fixed: 3 independent fresh-world 80-step trajectories = 240 real actions and 240 state queries per run (92,160 total verification actions across 384 runs); not counted against discovery budget.
- Strict open-loop evaluation never resynchronizes model state to reality; truth-state-resynchronized evaluation is separate and used for held-out transition accuracy/construction success.
- CPU is `time.process_time()`; memory is `tracemalloc` peak per run. No GPU/LLM/paid APIs.
