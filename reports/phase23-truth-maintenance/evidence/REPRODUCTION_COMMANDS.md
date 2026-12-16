# Phase 23 Reproduction
```bash
cd /Users/harshvardhansinghshekhawat/phase23-truth
# verify freeze hashes
python3 - <<'PY'
import json,hashlib
from pathlib import Path
f=json.load(open('reports/phase23-truth-maintenance/raw/freeze.json'))
for p,h in f['files_sha256'].items(): assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
print('freeze OK',f['frozen_commit'])
PY
# primary fresh Phase23 sealed benchmark (24 new envs)
python3 -m phase23.run_phase23 --suites sealed23 --budgets 100,500 --configs A,B,C,D,E,F,G,H,I --timeout 3.0 --out reports/phase23-truth-maintenance/raw
# regression historical/Phase22-sealed/Phase22-fresh (staged configs A,C,D,F,H,I)
python3 -m phase23.run_phase23 --suites historical,sealed,fresh --budgets 100,500 --configs A,C,D,F,H,I --timeout 3.0 --out reports/phase23-truth-maintenance/raw/regression
```
Frozen commit: 12091e0; baseline Phase22 results: a62951e. Fresh Phase23 benchmark reduced from 100 target to 24 envs (12/12 split) due time budget; mechanism diversity prioritized, report honest reduced sample. No external LLM/paid API; CPU-first; production/Rust core unchanged.
