# Phase 21-Q Reproduction Commands

```bash
cd /Users/harshvardhansinghshekhawat/phase21-audit

# Verify frozen Phase21 implementation hashes
python3 - <<'PY'
import json,hashlib
from pathlib import Path
f=json.load(open('reports/phase21-latent-discovery/raw/freeze.json'))
for p,h in f['files_sha256'].items(): assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
print('Phase21 freeze hashes OK',f['frozen_commit'])
PY

# Verify raw Phase21 figures/denominators
python3 -m phase21_audit.audit_core

# Wrong-proxy shortest distinguishing sequences (re-runs frozen E/D models in memory)
python3 -m phase21_audit.proxy_audit

# Controlled oracle interventions A/B/C
python3 -m phase21_audit.interventions

# Diagnostic fixes, timeout retries, informative root observations, exact reference
python3 -m phase21_audit.fixes

# Hallucination/false-SAFE/uncertainty/monitor audit
python3 -m phase21_audit.error_audit

# Fresh sealed benchmark (frozen evaluator commit 1ca6ef1; evaluator/manifest hash in raw/sealed_freeze.json)
python3 -m phase21_audit.run_sealed --budgets 100,250,500 --configs A,B,C,D,E --timeout 2.5 --out reports/phase21-root-cause-audit/raw/sealed_results.json

# Syntax check
python3 -m py_compile phase21_audit/*.py
```
