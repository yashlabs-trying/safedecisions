# Phase 21 Reproduction Commands

Run from the worktree root:

```bash
cd /Users/harshvardhansinghshekhawat/phase21-latent

# Branch/commit provenance
git branch --show-current
# research/phase21-incremental-latent-discovery
git rev-parse HEAD
# expected after results commit: see git log; frozen implementation commit is 75b0fa4
git log --oneline -6

# Verify frozen implementation hashes before trusting the run
python3 - <<'PY'
import json, hashlib
from pathlib import Path
f = json.load(open('reports/phase21-latent-discovery/raw/freeze.json'))
for p, h in f['files_sha256'].items():
    assert hashlib.sha256(Path(p).read_bytes()).hexdigest() == h, p
print('freeze hashes OK', f['frozen_commit'])
PY

# Full benchmark: 36 envs x 5 configs x 7 budgets = 1,260 runs
python3 -m phase21.run_experiment \
  --budgets 5,10,20,50,100,250,500 \
  --configs A,B,C,D,E \
  --splits dev,holdout \
  --seed 2026 \
  --timeout 2.5 \
  --out reports/phase21-latent-discovery/raw/phase21_results.json

# This writes:
#   reports/phase21-latent-discovery/raw/phase21_results.json      (all 1260 runs + summaries + manifest)
#   reports/phase21-latent-discovery/raw/phase21_summaries.json    (aggregates)
#   reports/phase21-latent-discovery/raw/hypothesis_attempts.jsonl.gz (every hypothesis attempt/outcome)

# Fast smoke test (do not overwrite raw results)
python3 -m phase21.run_experiment \
  --ids p21_flag_dev_gate,p21_delay_dev_signal \
  --budgets 20,100 --configs A,B,C,D,E --splits dev \
  --timeout 2.5 \
  --out /tmp/phase21_smoke.json --no-attempts-file

# Syntax check
python3 -m py_compile phase21/*.py
```

## Recorded run

- Frozen implementation/benchmark commit: `75b0fa4` (baseline Phase20 results `d0c3713`, Phase20 frozen implementation `9733750`, Phase19 audit `5704101`, Phase17 `c80d505`).
- Environment: 36 worlds = 30 hidden mechanism worlds + 6 observable controls; 18 dev / 18 held-out; frozen manifest in `phase21/benchmark_manifest.json` and copied to `evidence/benchmark_manifest.json`.
- Full run: **1,260 records**, **211.5 s** sequential wall time on the recorded host; per-run wall timeout **2.5 s**; CPU only; no runtime LLM calls, no GPU, no paid APIs; production `phase17/` and Rust core unchanged.
- All 1,260 records are in `raw/phase21_results.json` (16 MB). Aggregates in `raw/phase21_summaries.json` (3.3 MB). Every hypothesis attempt/outcome (77,469 for D; 78,722 for E plus baselines) is preserved in `raw/hypothesis_attempts.jsonl.gz` (2.1 MB).
- Trace extracts in `traces/`; freeze/manifest/reproduction in `evidence/`.

## Evidence layout

| Path | Purpose |
|---|---|
| `raw/phase21_results.json` | Every run: config/budget/env/seed, metrics, first contradiction/need-state/hypothesis/validation action indices, attempt counts, open-loop 1000-step horizon metrics, learned rule summary, cost/timing, errors/timeouts, attempt sample |
| `raw/phase21_summaries.json` | Aggregates overall / split / config × budget / category × split; success/cost/horizon/failure counts |
| `raw/hypothesis_attempts.jsonl.gz` | Every hypothesis attempt record (run_id, env/config/budget, index, family, params, initial, action index, outcome, detail) |
| `raw/freeze.json` | Frozen commit and SHA-256 of every `phase21/*` file + manifest; counts, budgets, timeout, command |
| `traces/*.json` | 11 selected success/failure traces with attempts sample, learned rule, metrics, contradiction trace, open-loop metrics |
| `evidence/benchmark_manifest.json` | Frozen 36-env interface manifest (ids, category/split, randomized action IDs, arities) |
| `evidence/freeze.json` | Copy of freeze provenance |
| `evidence/REPRODUCTION_COMMANDS.md` | This file |

## Metric definitions (short)

- Genuine hidden discovery: hidden non-ambiguous env; ≥1 latent variable automatically introduced; independent fresh-sequence validation passed; strict open-loop 80-step complete on unseen 1000-step held-out schedule. Stricter 1000-step complete reported separately.
- Construction success: strict open-loop 80-step emitted and exact every step.
- Correct refusal (ambiguous): whole-model refusal/UNKNOWN or zero emitted predictions on stochastic env.
- False latent invention: any latent variable introduced on a negative-control observable env.
- Hypothesis attempts vs targeted environmental experiments vs construction attempts vs real actions are recorded separately; see `ATTEMPT_EFFICIENCY.md`.
