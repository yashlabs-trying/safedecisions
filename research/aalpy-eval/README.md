# AALpy Independent Evaluation Workspace

Pinned upstream: DES-Lab/AALpy f4cf6d6 (v2.0.0), MIT. See `results/provenance.json`.
Generic interaction bridge: `harness/core.py`. Environments: `environments/`. Reproducible experiments: `experiments/exp_*.py`. Machine-readable results: `results/`. Learned automata and translated specs: `learned_models/`. Reports: `reports/AALPY_MASTER_REPORT.md` and focused reports.

Run from this directory with the isolated venv:

```sh
R=/Users/harshvardhansinghshekhawat/aalpy-research-20261214
cd "$R/safedecisions-aalpy-eval/research/aalpy-eval"
PYTHONPATH=. "$R/venv-aalpy/bin/python" experiments/exp_native.py
PYTHONPATH=. "$R/venv-aalpy/bin/python" experiments/exp_a.py
# ... exp_b.py through exp_m.py; see reports/AALPY_MASTER_REPORT.md and results/provenance.json
```

Frozen REALITY-QUAL worlds are copied read-only into `environments/frozen_reality_qual_worlds.py` with sha256 in `environments/frozen_reality_qual_worlds.sha256`; original datasets were not modified. `upstream/` is a local clone and is gitignored. No production core changes, no push.
