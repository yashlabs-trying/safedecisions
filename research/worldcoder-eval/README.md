# WorldCoder independent evaluation workspace

Implements Phase 16-B independent research, reverse engineering and adversarial qualification of
`haotang1995/WorldCoder` at upstream commit `9d9fc8d55b7537e2cc1e667a13185a0f2c9d9404` (MIT).

Layout:
- `upstream/WorldCoder/` — pristine upstream clone (third-party source, kept on disk; ignored by outer git).
- `harness/` — generic interaction bridge, sandbox, LLM budget guard/runner, OpenAI→Ollama shim, metrics.
- `environments/` — frozen REALITY-QUAL worlds/manifest copies (SHA-256 recorded), 36-case suite, transfer and causal suites.
- `experiments/` — reproduction scripts for Tests A–J, native reproduction, efficiency, report builder.
- `results/` — machine-readable JSON results and `WORLDCODER_SUMMARY.json`.
- `traces/` — generated programs, revisions, LLM call logs, counterexamples, native artifacts.
- `reports/` — 13 required reports + efficiency report + machine-readable summary.

Reproduce (from this directory with the evaluation venv):
```
source ../../../venv-wc/bin/activate
python experiments/test_e_long_horizon.py
python experiments/test_f_hallucination.py
python experiments/test_b_efficiency.py
python experiments/test_c_causal.py
python experiments/test_d_falsification.py
python experiments/test_g_transfer.py
python experiments/test_h_drift.py
python experiments/test_j_rl.py
python experiments/provenance.py
python experiments/native_repro.py
# genuine local Ollama runs require: ollama serve; python harness/llm_shim.py (port 8099)
python experiments/llm_suite.py a b c d g i
python experiments/test_i_efficiency.py
python experiments/build_reports.py
```
Paid API spend: $0; local Ollama qwen2.5-coder only. No production integration; no push/publish.
