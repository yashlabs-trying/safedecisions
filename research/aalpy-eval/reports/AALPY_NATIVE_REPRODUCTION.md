# Native Reproduction

## Provenance and installation

- Upstream: `https://github.com/DES-Lab/AALpy`
- Commit: `f4cf6d61968f9d04f6b5a1007480b4b1c6fce44b` (commit date 2026-12-13 18:41:13 +0100)
- `git describe`: `v.2.0.0-6-gf4cf6d6`; `pyproject.toml` version `2.0.0`
- License: MIT (`LICENCE.txt`; Copyright (c) 2026 Edi Muskardin, TU Graz — SAL DES Lab, Silicon Austria Labs)
- Installed editable from pinned checkout in `/Users/harshvardhansinghshekhawat/aalpy-research-20261214/venv-aalpy` (Python 3.12.15, macOS arm64, CPU-first, no GPU/API/LLM dependencies).
- Test output preserved in `results/native_pytest.txt`: `1456 passed, 15557 skipped, 1 xfailed, 10 warnings, 81 subtests passed in 12.13s` (full `pytest -q --timeout=60`; skipped tests are the repository's exhaustive/marker-gated sweeps; they were not claimed as run).
- Reproduce: `cd upstream && /Users/harshvardhansinghshekhawat/aalpy-research-20261214/venv-aalpy/bin/python -m pytest -q --timeout=60`.

## Native support found in installed version

Supported automata: `Dfa`, `MealyMachine`, `MooreMachine`, `StochasticMealyMachine`, `Mdp`, `MarkovChain`, `Onfsm`, `NDMooreMachine`, `Sevpa`, `Vpa`.

Supported learning families: active deterministic `run_Lstar`, `run_KV`, `run_Lsharp`, `run_adaptive_Lsharp`; stochastic `run_stochastic_Lstar`; nondeterministic `run_non_det_Lstar`, `run_abstracted_ONFSM_Lstar`; passive `run_RPNI`, `run_GSM`, `run_EDSM`, `run_k_tails`, `run_Alergia`, `run_Alergia_GSM`, `run_Alergia_EDSM`, `run_active_RPNI`, `run_active_Alergia`; resetless `run_hW`. **No TTT implementation exists in this checkout.** Full public API inventory: `results/api_inventory.json`.

## Reproduction results (`results/native_reproduction.json`)

| Reproduction | Result |
|---|---|
| Random 6-state DFA, 2-symbol alphabet, L* + PerfectKnowledgeEqOracle | learned 6 states; exact bisimilar = true; residual cex none |
| Random 8-state Mealy, 3 inputs / 2 outputs, PerfectKnowledgeEqOracle | L*: 8 states, exact true, 442 learning steps, <1 ms; KV: 8 states, exact true, 276 steps; L#: 8 states, exact true, 246 steps |
| 3-state Moore machine | learned 3 states, exact bisimilar true |
| Hidden internal state (`HiddenAfterThreeEnv`, threshold 3) via EnvSUL + bounded L* | learned 4 states, 100% on 200×40 held-out predictions, 44 logged membership queries, 279 real actions |
| Stochastic coffee-machine MDP via `run_stochastic_Lstar` | learned `Mdp` 3 states from 3-state ground truth in 0.005 s, 2000 learning queries / 4969 learning steps, `n_c=5`, `n_resample=50`, stop after 3 rounds; persisted model dict in result JSON |
| Deterministic L* on stochastic `NondetFlakyEnv` | aborted by native `NonDeterminismError` after 18 real actions: conflicting outputs `{"last":"drop"...}` vs `{"last":"ok"...}` for `('send',)` |
| Reactive `ComboLockEnv` (4 states) via L* | 4 states, 100% on 200×30 held-out predictions, 271 real actions, 12 oracle queries |

Native serialization was verified through `save_automaton_to_file` API inspection (DOT/string/image formats via pydot); research artifacts use the harness's own deterministic JSON representation (`model_to_dict`) because AALpy has no native JSON automaton format.

## Notes

- Native academic examples work; all deterministic examples were independently checked against their source automata (`bisimilar` or held-out execution), not merely compiled.
- The deterministic-vs-stochastic failure is a guardrail, not a silent wrong model: `CacheSUL` raises `NonDeterminismError` when incompatible outputs are observed for the same word. However, this depends on repeated queries; bounded oracles may not trigger it (see Test E/H false-acceptance findings).
