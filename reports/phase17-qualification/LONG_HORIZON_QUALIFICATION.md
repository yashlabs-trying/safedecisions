# Long-Horizon Qualification (V2)

Horizons evaluated: 1,10,20,40,70,80,100,250,1000,10000. Requested 80-step results are reported for all 120; horizons >80 for discovered successful models (real software capped at 250 due actual-execution cost; n=48 eligible for 10k).

## Conditions

1. **Known exact models (evaluator control):** manually constructed exact resource_gate model (independent leading v2-fami-002) matched **10,000/10,000** transitions, complete=True, first_error=None.
2. **Automatically discovered unfamiliar models, strict open-loop (no reality state feedback):** among 56 successful discovered models (exact under resynced 80-step tests), open-loop complete:
   - 1 step 56/56 (100%), 10 steps 55/56 (98.2%), 20 steps 55/56 (98.2%), 40 steps 54/56 (96.4%), **70 steps 52/56 (92.9%)**, **80 steps 52/56 (92.9%)**, 100 steps 51/56 (91.1%), 250 steps 49/56 (87.5%), 1,000 steps 38/48 (79.2%), 10,000 steps **36/48 (75.0%)**.
   - Across all 120 requested environments, strict open-loop 80-step complete = **57/120 (47.5%)**; resynchronized-conditioned 80-step complete both test trajectories = 56/120 (46.7%). Mean per-transition accuracy open-loop all-120 = 73.91%.
   - First error among 56 open-loop successes: 12/56 failed within 10k; median first error **127.5 steps** (range 8–8769); examples: square_nonlinear step55/257, trigger_rebind steps8/61/474, rare_exception step3636, counter_ops step91, resource_gate step106, threshold_alarm step149.
3. **Incomplete/incorrect learned models:** resynchronized errors already occur in 64/120 (failed construction); open-loop complete 57/120 overall. `step_change_hidden` fails at step 1 (UNKNOWN); hidden partial observation fails onset step 6–56; modular mechanisms fail by step 1–16; compiled-but-wrong models (46 compile_ok not successful) are not counted as construction successes. QualifiedSimulator abstention/rejection raises accepted accuracy to 88.6% at 80.9% coverage open-loop, but accepts hidden wrong models at 100% coverage and 83.2% accuracy.
4. **Environments that change during execution:** dynamic_change category: 10/15 resync success, 7/15 open-loop complete80, 5/10k complete among eligible; step_change_hidden 5/5 UNKNOWN/incorrect; trigger_rebind/version_threshold can pass initial 80 but open-loop errors at steps 8/61/74/474 etc; DriftMonitor detects behavioral contradiction at first observable mismatch on tested cases (including step1/74), but no automatic correction is integrated into `discover_environment`; no closed-loop repair performed in V2 qualification.
   Closed-loop conditioned prediction (feeding observed truth state each step) is not simulation; it gives 56/120 complete exact under resynchronized tests and is reported separately from open-loop (mean 80-step accuracy improvement from 73.9% open-loop to ~83.2% resynced).
   Planner-selected trajectories: greedy model planner on 12 successful subset produced only 3 complete plans; 9 stalled before 80 steps due acyclic/stuck actions or model-inconsistent action masks; among emitted plans completion 3/12 (not evidence of long-horizon planning reliability).

## Answer

**Can the system automatically discover a genuinely unfamiliar environment and simulate it accurately for 80 consecutive steps without LLM/reality access?** Only for a subset: 57/120 (47.5%) all requested, 52/56 (92.9%) among models that passed development validation; not for hidden/latent, modular, coupled resource, SQLite UNIQUE, or git. Complete 10,000-step fidelity among successes is 36/48 (75% of eligible non-real, 30% of all requested). This does not satisfy 95% 80-step or 90% 10k targets.
