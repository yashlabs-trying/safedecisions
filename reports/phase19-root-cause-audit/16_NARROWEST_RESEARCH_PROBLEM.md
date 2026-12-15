# 16 — Narrowest Original Research Problem

## Recommended problem

**Learning predictive state representations and executable transition models for partially observable, structured mechanisms from interaction, with verified identification/refusal when behavior is unidentifiable.**

More operational formulation:

> Given observations/actions/rewards from an unknown deterministic or stochastic structured environment, automatically construct a finite Markov/predictive state abstraction (latent variables/filters sufficient for future behavior) and accurate executable local transition/precondition/effect rules, while returning calibrated UNKNOWN/refusal for hidden or out-of-class mechanisms that cannot be identified from available data.

## Why narrowest, not broader

- Not "build a better simulator": exact GraphIR already executes 8/8 deterministic specs 1000/1000; execution/simulation is not bottleneck. Improving search without state representation fails hidden tasks.
- Not "add memory": Phase18 memory yields efficiency on repeated templates and negative-transfer rejection, not novel hidden-state solution.
- Not "scale synthesis samples": mod/coupled still UNKNOWN with 1800 informative exposed observations; unbounded search is not the issue.
- The smallest missing scientific capability common to dominant failures is **automatic construction of sufficient predictive state + executable rules**, including deciding when observable data cannot identify latent state. Sub-problems: latent-state discovery/filtering; joint discrete/arithmetic rule synthesis; experiment design to separate observation coverage vs hypothesis class; verification/identifiability boundary.

## Testable success criteria (suggested for next phase)

1. On V2 120 and hidden20, improve construction above56/120 and hidden above0/20 using automatic latent-state construction (no manual oracle injection), with strict open-loop80 and two/three-trajectory judging.
2. Return UNKNOWN/contradiction for genuinely unidentifiable hidden/stochastic cases rather than SUPPORTED wrong rules with high coverage.
3. Exact or near-exact recovery of structured mechanisms (mod/coupled/entity/sqlite) from interaction with bounded action budget; measure first-error state coverage and executed condition coverage.
4. Transfer/long-horizon: 10,000-step open-loop valid schedules for learned models on at least solved categories; versioned drift detection/invalidation.
5. Verification: forbidden any mutation to flip UNSAFE->SAFE or permit wrong RL experience without independent evidence; content-addressed certificates and condition coverage.

## Falsifiable hypotheses for next research

- H1: Latent-state filtering/abstraction will recover a substantial fraction of hidden20 while history-k features fail.
- H2: Symbolic class enrichment (unbounded arithmetic/register rules) plus joint search will solve informative mod/coupled where current bounded class returns UNKNOWN.
- H3: Active experiment selection targeting conflicting/rare state-action conditions will improve sqlite/threshold/delayed/entity beyond passive budget scaling.
- H4: Verification/identifiability gating will convert false-SAFE errors into UNKNOWN at acceptable coverage cost.
