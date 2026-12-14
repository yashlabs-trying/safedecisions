# Paired interventions on the original failures

| Change made to the failed decision | Recovered / 38 |
|---|---:|
| A append a precise optimization instruction |6|
| B retain simulation and substitute deterministic selection |38|
| C correct the relevant input state |0|
| D append legal indices |6|
| E append the verified optimal index |17|
| F correct execution and termination |0|
| G use public arithmetic directly |38|

Twenty-one failures persisted through all three prompt changes, even the optimal-index hint. The six A recoveries and six D recoveries overlapped on four tasks. Every failure recovered by A or D was also recovered by E. The 21 persistent errors are direct evidence that adding more correct information was insufficient with this particular prompt and decoder.

B is a single sufficient component substitution for every failure, with a 95% Wilson interval of 90.82–100% on these selected cases. G also eliminates exploration. C and F are identity controls, because the original state and guard or artifact result already agreed with independent arithmetic. They require no additional model call. Their zeros describe unchanged outcomes, not an estimate from repeated trials. A changes the prompt only. There is no accessible latent goal to replace. The six gains cannot be attributed uniquely to semantic understanding. D and E use oracle information for diagnosis and never enter the fresh prompts. A, D and E used 114 additional local calls. Candidate output is checked by the original bounded executor.

[Per-task recovery flags](raw/interventions.csv) show which single changes sufficed. There is no unique minimum among multiple successful one-component interventions. Reporting B as sufficient does not imply the model lacked all other abilities. No stronger model was necessary for these 38 public arithmetic problems. No inference is supported about harder environments from this selected subset.
