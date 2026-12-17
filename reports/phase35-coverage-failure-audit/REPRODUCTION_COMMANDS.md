# Phase 35 Audit Reproduction Commands
Worktree `/Users/harshvardhansinghshekhawat/phase35-verifier`, branch `research/phase35-coverage-failure-audit`, base `a5874aa`. Frozen Phase34 baseline DB: `/Users/harshvardhansinghshekhawat/phase34-fixed840-verifier/reports/phase34-fixed840-qualification/raw/fixed840.sqlite3`. Local only; AutumnBench held out. CPU Python `/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python`.

```bash
cd /Users/harshvardhansinghshekhawat/phase35-verifier
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
PYTHONPATH=. $PY -m phase28.build
# resumable audit: each world + both trajectory rows committed in one per-world transaction (SQLite WAL/FULL); rerun same command resumes missing/invalid worlds
PYTHONPATH=. $PY -m phase35.audit --out reports/phase35-coverage-failure-audit/raw/audit --jobs 6
PYTHONPATH=. $PY phase35/analyze.py
```
Audit DB `raw/audit/audit.sqlite3`: worlds307, trajectories614, failures table preserves the187 first-pass retry failures (caused by tuple/list selected-descriptor comparison bug; fixed and resumed; final307/307 replay rows match baseline metrics/descriptors/hashes; unresolved0). Baseline verification in `evidence/baseline_verification.json`; representative payload/replay traces in `traces/representative.json`; full stats/results in `analysis.json`. The audit replayed the frozen Phase34 ungated selector (`phase34/elimination.py` verified hash-identical to `6f44642`) on all307 failed worlds and tested every final-pool candidate on both80 tapes exhaustively; behaviorally-correct audit used independent `is_equiv` only on candidates passing both80 tapes (cap50000 pairs; no caps/unresolved); B32 fallback predictions decoded independently from stored Phase32 B selected descriptors.
