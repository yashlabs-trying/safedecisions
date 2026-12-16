# Phase 24 Reproduction Commands
Working tree: `/Users/harshvardhansinghshekhawat/phase24-discovery` (branch `research/phase24-generalized-mathematical-discovery`; frozen baseline Phase23 `9a6adeb`; freeze commits `df53f37` and harness fix `a882494`). CPU-only; no LLM/paid APIs; no production/Rust changes; no remote pushes.

```bash
cd /Users/harshvardhansinghshekhawat/phase24-discovery
# 1. Functional persistent-memory lifecycle + cross-process proof
PYTHONPATH=. python3 phase24/memory_functional_test.py
# 2. Full fresh sealed suite: 100 envs x configs A-I x budget 100 (900 runs, timeout 3s)
PYTHONPATH=. python3 phase24/run_phase24.py --configs A,B,C,D,E,F,G,H,I --budgets 100 --timeout 3 --out reports/phase24-mathematical-discovery/raw/sealed24_b100.json
# 3. Staged budget curve: 20-env v0 subset x configs A-I x budgets 10,25,50,100,250,500 (1080 runs, timeout 2s)
PYTHONPATH=. python3 phase24/run_phase24.py --configs A,B,C,D,E,F,G,H,I --budgets 10,25,50,100,250,500 --variants 0 --timeout 2 --out reports/phase24-mathematical-discovery/raw/sealed24_staged_v0.json
# 4. Persistent-memory curriculum: 100 training envs, heldout checkpoints 0/10/25/50/100
PYTHONPATH=. python3 phase24/run_curriculum.py --budget 80 --eval_budget 100 --timeout 2 --out reports/phase24-mathematical-discovery/raw/curriculum_results.json
# 5. Separate oracle diagnostics (never mixed into benchmark scores)
PYTHONPATH=. python3 phase24/oracle_diagnostics.py
```
Seeds: normal runner `--seed 2026`; per-env construction seed `2026 + idx*53`; primary evaluation schedule seed `920000 + idx*137`; benchmark manifest seeds in `raw/sealed24_manifest.json`; curriculum seed systematically set in `phase24/curriculum24.py`. A full budget-500 run over all 100×9 was attempted and aborted because construction evaluation cost/slow models exceeded the practical timeout; staged v0 budgets through 500 are reported, and full 100 at budget 100 is the primary fresh result. Exact scoring definitions are in `raw/derived_summary.json` and `phase24/run_phase24.py`. Raw results are JSON; no post-freeze code edits occurred after `a882494`.
