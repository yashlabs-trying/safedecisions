# Next Research Direction (Phase27)
## Single narrow problem
**Candidate generation, adversarial rival generation, and missing-hypothesis detection/reconstruction.** Phase26 demonstrates the selector can pick the right candidate when supplied: 20/21 oracle complete80 on historical21 with~1.6 actions; but zero-action simplest/original also20; fresh sealed26 oracle complete80 only7/30 because 26/30 candidate-bearing scenarios lack a completable candidate/singleton populations. More selector work has saturated.
Concrete Phase27 plan:
1. Implement executable rival generation (guarded threshold, hidden counter/timer, delayed/conditional effects, initial/dependency/update-order mutations) with consistency filtering and complexity budget; test if rivals expose both-wrong/agreement cases (current 1/21 dual, all fresh both-wrong candidate pairs).
2. Implement missing-hypothesis detection via structured residuals/shared errors/collision inconsistencies and local reconstruction (Phase25-Q residual flags45–56% but no reconstruction; oracle full-state +50pp accuracy); return UNKNOWN if reconstruction fails.
3. Expand AAMI experiments to budgets/candidate populations4–64, noisy/stochastic observations, no-reset/real software interfaces; freeze fresh benchmark100 (current30); compare candidate-generation improvements vs Phase25 D/E under matched budgets.
4. Add prediction-level semantic status/uncertainty/risk-coverage evaluation and independent verifier; don't certify truth from agreement/hashes.
5. Keep Phase26 selector/collision/pairwise components; fix dead code/edge cases; preserve honest reporting (config-mix, interpreter, avoidable vs unavoidable false selection).
