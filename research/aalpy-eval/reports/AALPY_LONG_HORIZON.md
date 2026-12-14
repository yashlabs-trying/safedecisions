# Long-Horizon Simulation Fidelity — Test F

## Setup

Frozen learned automata evaluated on horizons `1, 10, 100, 1000, 10000` transitions, seeds `[7, 17, 27]`, actions drawn uniformly from the available actions. Conditions: **open-loop** (same action stream to frozen model and independent environment), **closed-loop refinement** (on first mismatch run one active L* refinement with budget 5,000 real actions and the divergent trace as a sample, then evaluate post-refinement on a fresh trajectory), and **planner-driven** (minimal BFS research planner over the learned model to reach a target observable output substring, executed on the independent environment; AALpy has no built-in planner). Closed-loop was measured for horizons ≥100. Reproduce: `PYTHONPATH=. python experiments/exp_f.py`.

## Results (`results/test_f_long_horizon.json`)

### Exact learned models (finite, declared supported scope)

`sm_toggle_counter`, `sm_hidden_after_three`, `fs_v1_cap3`, `sw_v1_require_config`, `res_v1_cap2`:

| Horizon | Mean single-step accuracy | Complete trajectory fraction | Median first-error | Longest correct prefix |
|---:|---:|---:|---:|---:|
| 1 | 1.000 | 1.0 | none | 1 |
| 10 | 1.000 | 1.0 | none | 10 |
| 100 | 1.000 | 1.0 | none | 100 |
| 1000 | 1.000 | 1.0 | none | 1000 |
| 10000 | 1.000 | 1.0 | none | 10000 |

No refinement was triggered (0/3 seeds per horizon). All five research-planner goals were reached in the independent environment with 100% plan prediction accuracy: toggle `inc,inc`; hidden `activate×3,query`; fs `write(f0,1),write(f0,2)`; software `configure,install_dep,patch,run_tests`; resource `scale_up`. State divergence was zero on all runs. Thus **100/1,000/10,000-step targets PASS inside the exact/supported scope**.

### Omitted-mechanism stress tests

1. `dist_v3_omitted_delay` (6-state learned model under hidden cooldown, explicit cex length 5 exists): open-loop H=100 accuracy 1.000; H=1000 accuracy 0.9983, complete trajectory fraction 0.667, median first error 910, longest correct prefix 1000; H=10000 accuracy 0.9971, complete trajectory fraction **0.0**, median first error 1297, longest correct prefix 1630. Closed-loop: at H=1000 one seed refined (691 real actions) and post-refinement accuracy 1.000; at H=10000 all 3 seeds refined (691–694 actions) and post-refinement accuracy 0.9983 (still not exact). The explicit probe `enqueue,process,process,process,process` mismatched at step 5 (true `done:1,queued:0` vs predicted `done:0,queued:1`). The planner found no plan for goal `"done":1` in this underfit model because the target behavior is not represented.
2. `polarity_omitted_drift` (old model vs flipped actuator polarity): H=1 accuracy 1.000 (only `read/reset` happened), H=10..10000 accuracy 0.357–0.383, complete trajectory fraction 0.0, median first error step 4, longest correct prefix 4. Closed-loop refinement triggered on all seeds at H=1000/10000: relearned model in **619 real actions** per seed and post-refinement accuracy **1.000**. Planner-driven intended `inc,inc` for goal `"value":2`; model prediction 0% accurate and goal never reached in the real environment (both `inc` steps kept value at 0 under flipped polarity).

### Interpretation

- Long-horizon prediction is exact while the learned hypothesis is behaviorally exact; errors are deterministic and persistent once the model diverges.
- Long-horizon random testing alone can miss a known short counterexample (omitted delayed effect): 99.7% accuracy and 0/3 complete trajectories at 10,000 steps, with explicit cex never sampled; active conformance testing (Test C) is required to guarantee finding it. Test F also shows false assurance from aggregate accuracy: 99.7% accuracy hides a deterministic structural omission.
- Closed-loop reaction works: detection at first divergence plus active relearning/refinement recovered polarity drift to 100% in ~619 actions and improved cooldown underfit to 99.83–100%, but refinement is a full learning pass (not minimal local repair).
- The planner-driven condition exposes model errors directly: exact plans succeed, stale/underfit models produce plans that are wrong or unavailable in reality.

**Qualification status:** complete 100/1,000/10,000-step fidelity **PASS within exact finite supported models (100%)**; **FAIL across all stress models** (H=1000 complete-trajectory average across 7 cases ≈0.81 <95%; H=10000 ≈0.71 <90%; polarity drift 0%). Closed-loop refinement recovers with real cost; model execution alone is not a guarantee of long-horizon correctness.
