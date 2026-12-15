# Phase 22 Reproduction Commands

```bash
cd /Users/harshvardhansinghshekhawat/phase22-verification

# Verify frozen implementation hashes
python3 - <<'PY'
import json,hashlib
from pathlib import Path
f=json.load(open('reports/phase22-verification-engine/raw/freeze.json'))
for p,h in f['files_sha256'].items(): assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
print('Phase22 freeze hashes OK',f['frozen_commit'])
PY

# Historical regression: original Phase21 36 envs
python3 -m phase22.run_phase22 --suites historical --budgets 20,50,100,250,500 --configs A,B,C,D,E,F --timeout 3.0 --out reports/phase22-verification-engine/raw

# Independent regression: Phase21-Q sealed 32 envs (known regression suite)
python3 -m phase22.run_phase22 --suites sealed --budgets 20,50,100,250,500 --configs A,B,C,D,E,F --timeout 3.0 --out reports/phase22-verification-engine/raw

# Fresh qualification: 30 new unseen envs (frozen before run; 15/15 split)
python3 -m phase22.run_phase22 --suites fresh --budgets 20,50,100,250,500 --configs A,B,C,D,E,F --timeout 3.0 --out reports/phase22-verification-engine/raw

# Single-layer ablations (historical budget 500)
python3 -m phase22.run_phase22 --suites historical --budgets 500 --configs BS,BR,BX,BA,BU,BI --timeout 3.0 --out reports/phase22-verification-engine/raw/ablations

# Syntax
python3 -m py_compile phase22/*.py
```

Frozen implementation and suites commit: fa90bcf (baseline Phase21 results c6f9693). Raw results: `raw/historical_results.json`, `raw/sealed_results.json`, `raw/fresh_results.json`, `raw/ablations/historical_results.json`, `raw/phase22_combined_summaries.json`. Verification mutation tests: `raw/verification_effectiveness.json`.
