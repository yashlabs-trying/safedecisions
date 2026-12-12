# Counterfactual Planning Report

## Implemented mechanism

The existing engine already supports counterfactual comparison:
`safedecisions compare <spec> --actions ... --horizon H --budget B`.
For each candidate it returns:
* validity,
* immediate reward,
* unsafe-now,
* unsafe-reachable,
* bounded best reward,
* completeness/explored states.

## Sealed sample result

5 sealed tasks, first 6 palette actions, horizon 2, budget 5,000
(`reports/phase3/raw/counterfactual.json`):

* Mean valid alternatives per task: **3.4**.
* Unsafe-now alternatives: **0** in this sample.
* Counterfactual projections completed where the budget allowed; no model tokens.
* Candidate exploration is deterministic and uses the same typed action schema.

## What is missing

* No integrated **selection** policy yet (the engine compares; it does not choose and
  execute a candidate end-to-end).
* No LLM-generated candidates. Generation remains deterministic from the grounded
  action space.
* No action-cost model beyond the declared action cost and search budget; risk is
  limited to invariant checks.
* No counterfactual comparison on the full 30 sealed tasks.

## Decision

**CONDITIONAL / PARTIAL.** Counterfactual evaluation exists and is cheap, but it has
not yet demonstrated a decision-quality improvement over native search or the verifier.
Keep it as an engine capability; do not add a framework around it.
