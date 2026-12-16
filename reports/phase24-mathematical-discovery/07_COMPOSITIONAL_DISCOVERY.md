# Compositional Discovery (Config G)
## Implemented
`composed_hypotheses` composes simple generic components (booleans, counters, timers, modes) into multi-variable latent hypotheses by merging updates, initial values and variable names. Config G adds a bounded batch of compositions to the search; composition proposals are fitted/validated only by the normal pipeline. This is explicit hypothesis composition, not a dependency-graph learner: it does not infer arbitrary shared-variable graphs, update ordering, feedback loops or validate subsystem composition independently.

## Results
- Full fresh B100: G adopted 8 composed hypotheses out of 2,928 composition proposals; 5 adopted hypotheses were explicitly `composed`. However hidden discovery was 6/75, strict1000 1/75, construction 32/100, accuracy 61.40%, hallucination 33.64%, false-SAFE 24,989 — essentially identical to F (6/75, 1/75, 32/100, 61.51%, 33.51%, 24,920) and not better than A/B. Some composed hypotheses were adopted in FSM/state-alias/queue environments as wrong proxies; e.g. a bool_toggle+counter composition on a hidden FSM passed local validation but failed strict rollout.
- Compositional notation appears in 5 adopted mechanisms; dedicated composed_cf/two_indep environments did not show a significant success gain (composed_cf 1/5 hidden under G, two_indep 0/5), and unseen composition holdout results in the curriculum were not improved by compositional configs.
- No evidence that composition reduces required observations or improves generalization at this stage.

## Remaining work
Need local-mechanism discovery with shared variable/dependency inference, update-order search, feedback-loop detection and independent subsystem validation. Current component grammar (disjoint or coincident updates from a small component pool) is too narrow for the required five-mechanism compositions.
