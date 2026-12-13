# Phase 12 decision

**CONDITIONAL GO for a finite, supervised research sandbox. NO GO for autonomous real-world decisions, self-certified rewards or a claim of improved agent intelligence.** The stable Rust core is untouched. The experimental package is separate.

| Gate | Verdict | Basis |
|---|---|---|
| Existing simulation performance | CONDITIONAL GO | 68/68 tests, 1,299/1,299 permitted real transitions. Unchanged-binary throughput ratios were 97.0% single and 93.9% dual. The two-worker sample missed 95%. |
| Unfamiliar environment discovery | CONDITIONAL GO | 24 finite contracts across six categories, six development and 18 evaluation. Requires bounded schema or normalized observations. No arbitrary environment discovery claim. |
| Prediction accuracy | CONDITIONAL GO | 347/350 exact deterministic forecasts, 100% coverage. The two stochastic cases abstained on unseen inputs. |
| Uncertainty reliability | NO GO for unseen certification | The first promotion policy falsely verified three predictions. The correction requires direct support and marks zero brand-new cells verified. |
| Learning efficiency | CONDITIONAL GO | 313 versus 746 probes at 347 correct. Below 5×. The active symbolic control matched the hybrid without inference. |
| Real execution avoidance | CONDITIONAL GO | Twenty identical sweeps over confirmed inputs would avoid 90.37% of operations after counting acquisition and readback. The first pass cost more. |
| Economic efficiency | CONDITIONAL GO | Repeated disposable SQLite and file fixtures cleared 10×. Lightweight software workflows did not. Neural proposals added more than 14 minutes of inference across the 24 contracts. |
| Small-model intelligence improvement | NO GO | Qwen scored 6/16 direct and 6/16 with adaptive hints. Extra reasoning scored 9/16. No authorized frontier endpoint was available. |
| RL readiness | CONDITIONAL GO for supervised integration tests | Bounded sessions, provenance, evidence labels and replay-checked example exports. No automatic grading authority, Prime runtime integration or training claim. |

## What changed after evaluation

The original rules admitted an incorrect warehouse purchase and denied two valid purchases. The wrong stock threshold had fit every acquired observation. The repaired learner requires matching evidence for each verified state/action pair, invalidates confirmations on counterexamples and tries a small disjunction when the initial rule family fails. On reopening the same evaluation cases it spent 361 additional probes, including eleven rechecks, to support all 350 predictions. That finding is a remediation check. An independent new blind sample is still needed for a stronger assurance claim.

Keep the symbolic-only route as the default. Use neural suggestions as an optional research comparator. Keep external action authorization and independent grading separate. No merge, release, paid API use or further development phase.

## Evidence

* [Frozen protocol](PROTOCOL.md), [research](RESEARCH.md), [architecture](ARCHITECTURE.md) and [reproduction](REPRODUCE.md)
* [Blind accuracy, uncertainty and correction](LEARNING_RESULTS.md), [cost and performance](PERFORMANCE_AND_COST.md)
* [Small-model study](SMALL_MODEL.md) and [RL readiness](RL_READINESS.md)
* [Initial scores](raw/summary.json), [post-hoc audit](raw/posthoc.json), [agent comparisons](raw/agent_summary.json), [repeated-use measurements](raw/repeat_cost.json)
* Phase 11 bdcb0d3, frozen fixtures 1e930e7, original experiment 8bce713, repaired experimental code 770eee0. Run python scripts/phase12_verify.py to check the archived counts and preserved failures.
