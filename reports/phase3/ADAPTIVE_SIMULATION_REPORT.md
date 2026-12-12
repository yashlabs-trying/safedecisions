# Adaptive Simulation Report

## Status: DESIGN ONLY / NOT EVALUATED

The Phase 3 run budget was consumed by the interface fix, the fixed matched baseline,
the 30-task native search, and a 10-task sealed model subset. The adaptive router was
not implemented as a measured condition.

## Proposed minimal policy

```
if task is unsupported/unmodeled: UNKNOWN
else if a deterministic structured plan is available (expanded <= budget):
    native planner + verifier (Mode 2)
else if a proposed action exists and verification is cheap:
    verifier (Mode 1)
else if direct native operation is reversible and permitted:
    direct execution (Mode 0)
else:
    abstain/escalate (Mode 4)
```

Inputs: plan availability, search expansion estimate, action cost, reversibility,
invariant count, model uncertainty, and receipt freshness. No model confidence alone.

## Evidence that a router is warranted

* Native search solved **22/22 solvable** sealed tasks at zero model tokens and ~34
  native operations total.
* DeepSeek native on the same 10-task subset solved 5/10 and used 19 native ops /
  ~35k tokens; the verifier solved 5/10 with 9 ops but more wall time.
* Therefore the cheapest sufficient method varies by task; a router that prefers
  structured planning when a plan exists is justified.

## Evidence that it is not yet validated

* No measured adaptive condition, no ablation, no sealed 30-task router run.
* No uncertainty/reversibility features were modeled; the policy is a proposal.

## Next test

Freeze a router with the above rules, run it on the 30 sealed tasks, compare to native
search and DeepSeek native/verifier on success, tokens, native ops, and wall time.
Remove the router if it does not beat the simpler "native plan when available" policy.
