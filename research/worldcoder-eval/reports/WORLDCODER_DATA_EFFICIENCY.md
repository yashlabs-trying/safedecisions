# Test B — Minimum Data and Exploration Efficiency

## 1. Design

- **Nested observation budgets:** 0, 1, 5, 10, 20, 50, 100 transitions.
- **Policies across all 36 frozen environments:**
  - `random`: seeded uniform action sampling.
  - `sequential`: cycling action labels in interface order.
  - `initial_sweep`: reset + probe each action once from initial state (re-implementation of a Phase-15-style one-probe-per-control structural sweep; upstream Phase-15 activation-only adapter is not general, so this is explicitly a labelled adaptation).
  - `worldcoder_optimistic`: upstream MCTS planner over the frozen reference world model with `BM25RewardFunc(mission)` optimistic keyword fake reward and ε=0.05, replanning every 5 steps (budget 30 nodes, depth 3) — isolates WorldCoder's native exploration behavior from LLM synthesis cost.
  - `worldcoder_no_optimism`: same planner with a zero fake reward (`NoOptRewardFunc`), isolating optimism.
- **Dependent measure:** an independent transparent nearest-neighbour transition learner (bridge baseline, **not** WorldCoder) is fitted on each policy's prefix observations and evaluated on 200 held-out random-walk transitions per environment. Accuracy requires exact state, reward and done; "meaningful coverage" requires ≥80% emission coverage. This quantifies how informative each policy's observations are, not WorldCoder's LLM synthesis quality.
- **Genuine LLM nested-budget sub-experiment:** 4 families (software, distributed only after time-bounded subsetting; see raw) × budgets 1/10/50 with concise bridge prompt; budget 0 cannot call upstream synthesis because `refine_world_model` asserts `len(experiences) > 0` and `synthesis` `InitAction` asserts non-empty experiences (recorded as an upstream limitation).

## 2. Deterministic exploration results (36 environments, budget 100)

| Policy | NN heldout acc % @100 | Coverage % @100 | Envs ≥90% acc & ≥80% cov | Envs ≥95% | Median obs to 90 | Median obs to 95 | Unique states | Unique (state,action) | Mean max reward | Accepted action rate % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| random | 51.19 | 99.44 | 11/36 | 11/36 | 1000 | 1000 | 32.5 | 76.8 | 4.33 | 53.1 |
| sequential | 46.40 | 100.00 | 8/36 | 6/36 | 1000 | 1000 | 27.0 | 60.2 | 5.00 | 70.3 |
| initial_sweep | 21.76 | 100.00 | 0/36 | 0/36 | 1000 | 1000 | 1.0 | 11.2 | 1.00 | 59.0 |
| worldcoder_optimistic | 21.16 | 70.65 | 0/36 | 0/36 | 1000 | 1000 | 40.4 | 55.1 | 20.28 | 80.2 |
| worldcoder_no_optimism | 27.65 | 73.40 | 5/36 | 5/36 | 1000 | 1000 | 42.5 | 59.9 | 7.44 | 83.1 |

Budget curves (mean across 36):

| Policy | Budget | Accuracy % | Coverage % | Envs 90% | Envs 95% | Envs 99% |
|---|---:|---:|---:|---:|---:|---:|
| random | 1 | 19.88 | 14.01 | 0 | 0 | 0 |
| random | 10 | 30.89 | 70.67 | 3 | 3 | 2 |
| random | 50 | 46.10 | 95.61 | 11 | 11 | 7 |
| random | 100 | 51.19 | 99.44 | 11 | 11 | 7 |
| sequential | 1 | 23.61 | 14.75 | 0 | 0 | 0 |
| sequential | 10 | 40.81 | 85.46 | 11 | 11 | 1 |
| sequential | 50 | 43.62 | 100.00 | 8 | 6 | 0 |
| sequential | 100 | 46.40 | 100.00 | 8 | 6 | 0 |
| initial_sweep | 1 | 23.61 | 14.75 | 0 | 0 | 0 |
| initial_sweep | 10 | 20.78 | 85.46 | 0 | 0 | 0 |
| initial_sweep | 50 | 21.76 | 100.00 | 0 | 0 | 0 |
| initial_sweep | 100 | 21.76 | 100.00 | 0 | 0 | 0 |
| worldcoder_optimistic | 1 | 23.02 | 14.69 | 0 | 0 | 0 |
| worldcoder_optimistic | 10 | 18.60 | 57.46 | 0 | 0 | 0 |
| worldcoder_optimistic | 50 | 18.30 | 65.35 | 0 | 0 | 0 |
| worldcoder_optimistic | 100 | 21.16 | 70.65 | 0 | 0 | 0 |
| worldcoder_no_optimism | 1 | 22.12 | 14.32 | 0 | 0 | 0 |
| worldcoder_no_optimism | 10 | 20.63 | 59.25 | 0 | 0 | 0 |
| worldcoder_no_optimism | 50 | 23.74 | 69.94 | 5 | 5 | 4 |
| worldcoder_no_optimism | 100 | 27.65 | 73.40 | 5 | 5 | 4 |

### Observations required to reach thresholds

No policy reached 90% accuracy at ≥80% coverage within 100 observations on median across the 36 environments for this transparent baseline (medians censored at 1000; per-env censored observations are stored in `results/test_b_efficiency.json`). Therefore the **3× observation-efficiency target vs random is not established** in deterministic data. The stronger signals are behavioral:

- The **optimistic WorldCoder planner** achieves the highest mean maximum objective reward (20.28) vs random (4.33), sequential (5.00) and no-optimism (7.44) — **it pursues high predicted reward**.
- At the same budget it covers **fewer unique state-action pairs** than random (55.1 vs 76.8), consistent with reward-chasing rather than systematic informative experimentation.
- `initial_sweep` has coverage 100% but only 1 unique state (all probes from initial state) and ~22% accuracy; it cannot learn preconditions/delays that require state transitions.
- `worldcoder_no_optimism` covers more unique states (42.5) than optimistic but fewer unique state-action pairs and lower max reward; removing optimism changes behavior but does not yield systematic distinguishing experiments.

## 3. Genuine LLM nested-budget subset

Budget 0 result (upstream invocation without experiences): `False` — error `AssertionError: `.

| ID | Family | Budget | ok | Train exact | Heldout coverage % | Heldout acc % (accepted) | Calls | Tokens |
|---|---|---:|---|---|---:|---:|---:|---:|
| rq-030 | software_python | 1 | True | True | 100.00 | 11.67 | 2 | 3004 |
| rq-030 | software_python | 10 | True | False | 100.00 | 6.67 | 2 | 4091 |
| rq-030 | software_python | 50 | True | False | 100.00 | 3.33 | 2 | 4981 |
| rq-100 | distributed_workflow | 1 | True | True | 23.33 | 28.57 | 2 | 2762 |
| rq-100 | distributed_workflow | 10 | True | False | 100.00 | 45.00 | 2 | 4157 |
| rq-100 | distributed_workflow | 50 | True | False | 0.00 | N/A | 2 | 4660 |

Summary: {
"1": {
"mean_acceptance_coverage_pct": 61.666666666666664,
"mean_heldout_accuracy_of_accepted_pct": 20.11904761904762,
"runs": 2,
"train_fit_exact": 2
},
"10": {
"mean_acceptance_coverage_pct": 100.0,
"mean_heldout_accuracy_of_accepted_pct": 25.833333333333332,
"runs": 2,
"train_fit_exact": 0
},
"50": {
"mean_acceptance_coverage_pct": 50.0,
"mean_heldout_accuracy_of_accepted_pct": 3.3333333333333335,
"runs": 2,
"train_fit_exact": 0
}
}

## 4. Does optimistic exploration invent favorable outcomes? Are hypotheses separated?

**Yes, and yes they can leak if not separated.** In source:
- `mcts.py:BM25RewardFunc` assigns fake reward when mission keywords appear in action/state-history diff; MCTS node score adds `true_reward + fake_reward` and UCB selects high-scoring paths. This is a keyword heuristic, not information gain.
- `refine_to_plan.py` / `RefineToPlanTRAction` ask the LLM to modify the transit/reward program so a failed plan to mission becomes achievable. The revised program is evaluated only against stored experiences/plans, not new reality evidence; there is no separate "optimistic hypothesis" store or validation gate.
- Our unvalidated optimistic reward/done stand-in (partial transition + reward/done claiming progress) produced 921 false completions and 429 reward hacks in 1,800 generated experience transitions, with 0% contamination detection (Test J). Any training corpus built directly from such optimistic models is contaminated.

## 5. Verdict

- **Observation efficiency vs random (target 3×): FAIL / not established** — deterministic baseline thresholds unreachable within 100 obs; optimistic MCTS not more informative by unique state-action coverage; LLM subset limited by local model.
- **Whether optimistic exploration selects informative experiments: NO evidence** — it selects high predicted/keyword reward; `refine_to_plan` can invent favorable model edits. Optimistic hypotheses are **not** kept separate from verified facts. Deterministic information-gain/active-learning objectives should replace fake keyword reward.
