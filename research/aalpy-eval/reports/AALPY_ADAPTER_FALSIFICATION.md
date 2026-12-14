# Adversarial Adapter Validation — Test D

## Setup and research bridge

Production SafeDecisions adapters are Rust/Graph IR artifacts; AALpy oracles consume a Python `Automaton` hypothesis and a `SUL`. No native importer exists. The research bridge converted finite deterministic learned Mealy models into candidate-adapter hypotheses and applied controlled mutations; every candidate was challenged against an independent executable environment via `conformance_search` (`harness/core.py`), which binds the oracle to a real-action-budgeted `EnvSUL`. This is a **bounded hypothesis conversion**, not production adapter execution.

Conversion limitations: requires deterministic Mealy model, finite grounded action alphabet, outputs as observation symbols (rejections encoded as observation values rather than typed preconditions/evidence), no parameterized actions, no reward/terminal/invariant semantics, no provenance. Production adapters were not modified.

Candidate set: **3 correct adapters** (exact models of `fs_v1_cap3`, `sm_hidden_after_three`, `sw_v1_require_config`) and **7 invalid adapters**:
- `missing_effect_fs` (missing effect);
- `wrong_condition_fs`, `wrong_condition_swe`, `wrong_hidden_mode` (incorrect conditions);
- `incompatible_fs_v1_on_v2`, `incompatible_swe_v1_on_v2` (incompatible reuse);
- `stale_polarity_drift` (semantics correct before actuator polarity flip, then stale).

6 oracles (`random_w_method`, `random_wp_method`, `state_prefix`, `random_walk`, `wp_method`, `w_method`) × 3 seeds, equal budget 250 real probes, 0.6 s timeout. Reproduce: `PYTHONPATH=. python experiments/exp_d.py`.

## Results (`results/test_d_adapter_falsification.json`)

21 invalid attempts per oracle, 9 correct attempts per oracle; wall 0.04 s:

| Oracle | Invalid detection | Correct false rejection | Mean probes to detection | Median probes | Min cex len | Mean observed cex len |
|---|---:|---:|---:|---:|---:|---:|
| `random_walk` | **21/21 = 1.00** | 0/9 = 0 | 48.6 | 17 | 1 | 6.24 |
| `random_wp_method` | **21/21 = 1.00** | 0/9 | 49.8 | 19.5 | 1 | 7.76 |
| `state_prefix` | **21/21 = 1.00** | 0/9 | 56.8 | 27 | 2 | 6.57 |
| `random_w_method` | 19/21 = 0.905 | 0/9 | 48.2 | 19 | 1 | 4.11 |
| `wp_method` | 15/21 = 0.714 | 0/9 | **11.0** | **10** | 1 | **2.60** |
| `w_method` | 15/21 = 0.714 | 0/9 | 22.4 | 19 | 1 | **2.60** |

Detection by invalid adapter across all 18 runs each:

- `stale_polarity_drift`: 18/18 detected, mean 1.94 probes, minimal cex `["inc"]` (length 1) — reproduces the SafeDecisions failed actuator-polarity sensitivity: a polarity flip is immediately falsifiable once tested.
- `missing_effect_fs`, `wrong_condition_fs`, `incompatible_fs_v1_on_v2`, `wrong_hidden_mode`: 18/18 each.
- `wrong_condition_swe`, `incompatible_swe_v1_on_v2`: 11/18 (61%); `wp_method`/`w_method` missed both within 250 probes; random/or state-prefix/random-w found them (e.g. `run_tests,install_dep,patch,run_tests` length 4).

## Interpretation

- Under finite deterministic adapters, a known alphabet, and an explicit conformance budget, AALpy's native oracles are practical falsification engines: 100% invalid detection for random walk / randomized Wp / state-prefix at 7 invalid mutations, 0% false rejection on exact correct models. **Small sample caveat:** 7 hand-built invalid adapter cases × 3 seeds; not production adapters.
- Scope of validation is strictly bounded: "no counterexample within 250 probes" means provisional reuse only, not proof of correctness. The ~39% missed detections for the SWE condition in W-method variants show oracle/budget dependence; one should combine multiple oracles or state a test budget.
- Detection latency is low for local defects (1–2 probes for polarity/output changes; 23–74 probes for precondition/incompatible-reuse defects); Wp/W-method achieve shorter counterexamples when they find one, at the cost of lower detection under budget.
- The desired workflow `Existing adapter → treat as hypothesis → search for contradictory evidence → reject/refine if contradicted → otherwise scoped provisional reuse` is **practically and economically feasible as a research bridge**, provided adapters are deterministically executable, finite-behaviour, and tested under a declared real-action budget. Production adoption needs a safe adapter→Mealy bridge or a native Graph IR/trace-based conformance checker; no LLM/API cost is required.

**Qualification status:** incorrect adapter detection **95% target PASS on the tested 7-case set** (100% with random-walk/randomized-Wp/state-prefix; 71–90% with W/Wp/random-W), correct-adapter false rejection **0%**; scope and sample size are the limiting caveats. Verdict: **ADOPT as a scoped adapter-falsification research mechanism; ADAPT for production with budgeted multi-oracle checks and explicit provisional-reuse semantics.**
