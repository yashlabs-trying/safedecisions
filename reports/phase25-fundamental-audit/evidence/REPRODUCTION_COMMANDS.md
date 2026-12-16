# Phase 25-Q Audit Reproduction Commands
Worktree `/Users/harshvardhansinghshekhawat/phase25-audit` branch `research/phase25-independent-fundamental-audit`, based on Phase25 `d4e7839`. Use Spatial IR venv Python for numpy/scipy. No original implementation/benchmark modified; all diagnostics in `phase25_audit/` and reports/raw.

```bash
cd /Users/harshvardhansinghshekhawat/phase25-audit
PY=/Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python
PYTHONPATH=. $PY phase25_audit/audit_scorer.py            # independent recomputation/reconciliation
PYTHONPATH=. $PY phase25_audit/audit_failures.py           # verification/hallucination/horizon/hidden-dim audits
PYTHONPATH=. $PY phase25_audit/audit_identifiability.py    # collision/suffix BFS identifiability tests
PYTHONPATH=. $PY phase25_audit/audit_search_profile.py      # search scaling, timeout stacks, cProfile
PYTHONPATH=. $PY phase25_audit/audit_memory.py              # five-condition memory lifecycle test
PYTHONPATH=. $PY phase25_audit/audit_oracle.py              # oracle interventions on six failed fresh envs
PYTHONPATH=. $PY phase25_audit/run_audit_fresh.py           # independent 30-env audit benchmark, configs A/B/D/E/I
```
Additional checks: direct interpreter comparison for `p24_hidden_counter_gate_v4_holdout` under system Python and Spatial venv produced95.2% vs87.8%; hash seeds0–12 under venv all87.8. All raw results in `raw/`; no corrected result overwrote original Phase24/25 results. Total audit runtime ~14 min; peak RSS ~133 MiB; CPU-only, no LLM/paid APIs.
