# Test H — Scalability

Synthetic `ParametricRuleWorld` with bounded counters, toggles, modular advance and
dependency propagation. Explicit-state learner performs bounded BFS over reachable
states/transitions (caps: 2,500 states, 8,000 actions, 4s). Compact learner uses
deterministic rule synthesis with 260 action budget and 15s time limit.

| Configuration | Explicit complete | Explicit states / actions | Explicit time | Compact status | Compact accuracy | Compact time |
|---|---:|---|---:|---|---:|---:|
| independent_vars_2 | True | 160 / 1280 | 0.00s | SUPPORTED_WITHIN_SCOPE | 100.0 | 0.26s |
| independent_vars_4 | False | 896 / 8000 | 0.02s | SUPPORTED_WITHIN_SCOPE | 98.0 | 0.56s |
| independent_vars_8 | False | 1076 / 8000 | 0.02s | TERMINATED_TIME_LIMIT | n/a | 15.00s |
| independent_vars_16 | False | 1232 / 8000 | 0.03s | TERMINATED_TIME_LIMIT | n/a | 15.00s |
| alphabet_4 | True | 160 / 1600 | 0.00s | SUPPORTED_WITHIN_SCOPE | 100.0 | 0.29s |
| alphabet_8 | True | 160 / 2240 | 0.01s | SUPPORTED_WITHIN_SCOPE | 98.0 | 1.35s |
| alphabet_16 | True | 160 / 3520 | 0.01s | SUPPORTED_WITHIN_SCOPE | 81.0 | 1.43s |
| dependency_depth_5 | True | 160 / 1280 | 0.00s | SUPPORTED_WITHIN_SCOPE | 100.0 | 0.52s |
| dependency_depth_10 | True | 160 / 1280 | 0.00s | SUPPORTED_WITHIN_SCOPE | 100.0 | 1.22s |
| dependency_depth_50 | True | 160 / 1280 | 0.01s | TERMINATED_TIME_LIMIT | n/a | 15.00s |

## Measured boundary

- Explicit state: complete on 2 independent variables and small alphabets/depths; failed at 4 independent variables due action/state caps (896 states / 8,000 actions, still incomplete). Memory/time grow with state count.
- Compact synthesis: reached 4 independent variables (98% accuracy) in 0.56s; terminated at 8 and 16 independent variables (15s limit). Alphabet up to 16 completed (accuracy 81% at 16); dependency depth up to 10 completed 100%, depth 50 terminated at 15s.
- Exact boundary in this configuration: **~4 independent variables / 10 dependency depth / 16 alphabet**; beyond that bounded compact synthesis tends to time out or become incomplete. Compact representation avoided explicit state explosion and handled much larger transitions-per-rule throughput where it succeeded.
- Hidden local state machines are not solved by this benchmark; hidden-state parity returned UNKNOWN in Test A.

No claim of general scalability beyond tested bounds.
