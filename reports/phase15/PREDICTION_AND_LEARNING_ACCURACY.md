# Independent checks of model and decision quality

The [archive reviewer](../../experimental/phase15/review.py) does not import the compiler, planner or fixture execution code. It validates discovered node names, kinds, initial values, declared edges, opacity, each Graph IR guard and effect, the lower bound on plan length and actual trace order against the private manifest. [Separate execution readbacks](raw/effects.jsonl) reconstruct every selected operation on fresh replicas with and without calibration.

| Measure | Observed | Scope |
|---|---:|---|
| Relevant entity precision and recall |246/246|54 eligible requests, unrelated entities excluded|
| Directed edge precision and recall |240/240|Includes, import, FK and other declared relations|
| Guard templates and unit effects |246/246|All grounded nodes compared with the independent specification|
| First effect forecast |195/207 (94.20%)|Default enable command before correction, 95% Wilson 90.14–96.65%|
| Initial whole trajectory |42/54 (77.78%)|Independent replay under that prior|
| Post-acquisition effect precision |207/207|98.18–100%|
| First operational attempt after acquisition |54/54|93.36–100%, no retry|
| Operational coverage |54/60|90.00%, 79.85–95.34%|
| UNKNOWN |6/60|10.00%, 4.66–20.15%|

The blind 95% effect target was missed. The default-encoding counterfactual was evaluated **after** policy freeze using the selected order. It isolates the actuator parameter and is not a new blind online study. The correct action order was held fixed. Each unknown actuator was the target. Twelve initially wrong parameter choices would have left it inactive. In the operational run calibration preceded first execution. No post-hoc retry was needed.

The measured structural matches describe the declared grammar. Preserving records and settings was supplied policy, not automatic constraint induction. Initial state, enabled flags and FK or other required relationships were checked. Hidden side effects, undocumented requirements and arbitrary negative preconditions were outside this score. The simulator's internal safety verdict is conditional. Observed wrong accepted completions were 0/54 and protected-state violations 0/60 in F. The respective upper Wilson limits are 6.64% and 6.02%. No claim is made about true false-SAFE or false-UNSAFE rates outside this positive-path sample. The engine did not label unsupported objectives unsafe.

The 246/246 and 240/240 component intervals have lower Wilson bounds 98.46% and 98.42%. Shared graph templates, repeated entities and a common grader make these intervals descriptive. The case-level paired gain over B is 86.67 points, with a block bootstrap by graph position of 66.67–100 points. The comparison includes tool-interface differences.
