# Training evidence boundary

[120 records](raw/experience.jsonl) pair 60 unassisted selections with 60 deterministic demonstrations. Each carries a frozen source pointer, objective, intent where available, observed initial facts, proposed index, selected trace, cost, outcome, independent grader status, failed decision class and a separately observed alternative when available. The manifest resolves the exact menu, entity, price and dependency. The source arm is significant. No unassisted language interpretation was elicited in A. Null fields are intentional.

Verified alternatives refer to the independently executed F trajectory, not all enumerated branches. A failed selection may have an off-policy correction. The evidence supports supervised ingestion tests or future within-task preference comparisons. A final outcome does not assign causal credit to each step. Do not infer an on-policy return, train on unsupported tasks as failed repairs, or grade a prediction with the same prediction. All rewards are null. No RL, tuning or weight changes occurred.

A future learner would need evidence for unseen paraphrases, uncertainty-aware clarification, dependency discovery beyond the schema and transfer beyond fixed repair menus. Independent reward qualification remains NO GO.
