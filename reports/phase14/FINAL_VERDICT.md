# Phase 14 verdict

**CONDITIONAL GO for supervised finite repair selection. NO GO for autonomous engineering or a claim of additional intelligence from Qwen.**

The complete policy solved 48 of 60 held-out requests, up from 18 for unassisted Qwen and 23 using scoped simulation hints. It abstained on all 12 unsupported requests. The language-model proposal plus deterministic validation also achieved 48, as did deterministic enumeration alone. The measured benefit came from a small controlled grammar, explicit optimization, targeted observation and delegation. No extra solved task required Qwen.

| Gate | Decision | Reason |
|---|---|---|
| A Failure localization | GO | Reproduced every historical choice. Replacing the selector recovered 38/38, without inferring latent reasoning. |
| B Semantic correctness | CONDITIONAL GO | Controlled grammar matched the sealed labels. Four valid novel paraphrases were withheld. |
| C Intelligent delegation | GO within declared menu | Public arithmetic preserved 63/63 and eliminated all exploratory calls. |
| D First-attempt decisions | GO within fixtures | F chose the optimum on all 48 eligible requests. First feasible chose it on 24. |
| E Small-model agent effectiveness | CONDITIONAL GO for the combined system | E and F gained 50 points over unassisted Qwen. No marginal model value over G. |
| F Real-world generalization | NO GO for broad claims | Twelve held-out fault families, locally authored, with shared repair procedures. |
| G Economics | GO within fixtures | Model bypass reduced wall time in every measured domain. No reliable advantage over deterministic enumeration overall. |
| H Stable core | CONDITIONAL GO | No source change, regressions passed, single-worker timing bound unconfirmed. |
| I Security and reliability | NO GO for autonomous deployment | Observation integrity, races, recovery and aggregate process limits remain unresolved. |
| J Independent training evidence | NO GO for trusted reward labels | Replayable demonstrations only. All training rewards null. |

For the historical 38/38 and fresh 48/48 results the descriptive Wilson 95% intervals are 90.82–100% and 92.59–100%. Full-system accuracy over all fresh requests was 80.00% (68.22–88.17%). The model was unchanged. DeepSeek was BLOCKED. No paid inference, training, merge, publication or subsequent phase.

[Scorecard](FINAL_SCORECARD.md) · [Audit](FINAL_AUDIT.md) · [Causal interventions](CAUSAL_FAILURE_LOCALIZATION.md) · [Task benchmark](REAL_WORLD_BENCHMARK.md) · [Agent results](SMALL_MODEL_INTELLIGENCE.md) · [Issues](ISSUE_LEDGER.json) · [Reproduction](REPRODUCE.md)
