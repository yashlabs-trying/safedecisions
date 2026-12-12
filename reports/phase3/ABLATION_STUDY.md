# Ablation Study

## 1. Model-interface repair (necessary, not intelligence)

| Metric | Old adapter | JSON-mode adapter |
|---|---:|---:|
| Invalid outputs, native (19) | 17 | **6** |
| Invalid outputs, verifier (19) | 17 | **0** |
| Native success | 15/19 | 15/19 |
| Verifier success | 14/19 | 14/19 |
| Wall (verifier) | 638 s | 998 s |

The fix removes most parse failures but does not improve success. Empty content still
occurred at the provider (recorded as API errors). Interface gains must not be credited
to simulation.

## 2. Verifier on/off

Development (20): 16→15 success, 40→29 native ops, tokens roughly flat, wall +22%.
Sealed 10: 5→5 success, 19→9 native ops, tokens 36,316→22,444, wall 910→771 s.
The verifier reduces native operations but does not improve success; one loss is a
correct UNKNOWN on an unsupported trigger, and several failures were API errors.

## 3. Native search vs model

Sealed 10 subset:

| Metric | Native search | DeepSeek native | DeepSeek verifier |
|---|---:|---:|---:|
| Solved | **6/10** | 5/10 | 5/10 |
| Native ops | **7** | 19 | 9 |
| Model tokens | **0** | 36k | 22k |
| Wall | **<1 s** | 910 s | 771 s |

Native search wins one solvable task, loses none, and is orders of magnitude cheaper.
This is the largest positive ablation.

## 4. Counterfactual comparison

5 sealed tasks, 6 candidates, horizon 2: mean 3.4 valid alternatives; 0 unsafe-now.
No selection/execution policy was evaluated, so there is no measured decision benefit.

## 5. Not ablated

Advisor mode, hybrid goal translation, adaptive routing, and native snapshot/rollback
search were not run. No claim is made for them.

## Conclusion

Keep the native planner and the JSON-mode adapter. The verifier is optional waste
reduction with a safety abstention cost. The counterfactual layer is an engine
capability, not yet an agent policy.
