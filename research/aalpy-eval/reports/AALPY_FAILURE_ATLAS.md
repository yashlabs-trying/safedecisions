# AALpy Failure and Architectural Audit

All failures below were observed in this checkout/study. Environment seeds are those used in scripts (suite/test seed 20261214; conformance/transfer seeds 1–3/700+; hidden envs seed 21; held-out seeds noted). Reproduction commands are run from `research/aalpy-eval/` with `PYTHONPATH=. /Users/harshvardhansinghshekhawat/aalpy-research-20261214/venv-aalpy/bin/python <script>`. Relevant upstream source paths are relative to `upstream/aalpy/`.

## F-01 — Observation-table budget explosion on unbounded/large worlds
1. **ID:** F-01 (Test A budget aborts)
2. **Environment/seed:** `fs_frozen_reality_qual`, `db_frozen_sqlite`, `sw_frozen_git`, `res_frozen_infra`, `dist_frozen_dist`, `sm_unbounded_counter`, `fs_v2_unbounded`, etc.; seed 20261214; budget 20,000 actions/8 s.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_a.py`.
4. **Expected:** learn finite behavioral model or report best effort cleanly.
5. **Actual:** 17/36 aborted with `budget: action budget 20000 exhausted`; no model returned (one partial model available). No hypothesis emitted before failing round.
6. **First divergence:** budget exhaustion during observation-table closure/oracle testing; e.g. frozen SQLite (29 actions) and unbounded counters never close.
7. **Current hypothesis:** none returned for most aborts (`hypothesis_available=false`).
8. **Counterexample:** n/a (no hypothesis).
9. **Query history:** query logs for completed envs saved in `traces/A/`; aborted logs not preserved because SUL object lost after exception (gap in preservation).
10. **Source:** `learning_algs/deterministic/LStar.py:18`; `ObservationTable.py`; `base/SUL.py:144` cache.
11. **Root cause:** confirmed/modeling: explicit table learning requires state/observation finiteness and enough actions for `O(k n^2)` queries; unbounded observable state (sizes, counters, runs) makes state space infinite; large alphabets grow table quadratically; no abstraction/composition.
12. **Consequences:** no model/coverage for realistic frozen systems; wasted action budget; research target construction accuracy 19/36.
13. **Minimal correction:** external state abstraction/parameterized rule learning or per-mechanism decomposition; expose abort partial hypothesis; log queries on abort.
**Class:** modeling limitation + resource limitation.

## F-02 — Deterministic L* rejects stochastic SUL
2. **Environment/seed:** `sm_nondet_flaky`, native seed 11 + `exp_a` seed 20261214.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_native.py` or `exp_a.py`.
4. **Expected:** deterministic learner either refuses or models distribution.
5. **Actual:** `NonDeterminismError` after 18 real actions: conflict `{"last":"drop"...}` vs `{"last":"ok"...}` for `('send',)`.
6. **First divergence:** first conflicting repeated query.
7. **Current hypothesis:** none; test stochastic path native coffee MDP learned 3-state MDP.
8. **Counterexample:** `('send',)` conflicting outputs.
9. **Query history:** native result JSON.
10. **Source:** `base/SUL.py`/`CacheSUL` nondeterminism check; `learning_algs/stochastic/StochasticLStar.py:27`.
11. **Root cause:** deterministic Mealy/L* assumption; stochastic learning is a separate algorithm with statistical stopping.
12. **Consequences:** cannot model flaky/nondeterministic environments with L*; stochastic support requires SMM/MDP/ONFSM and many samples.
13. **Minimal correction:** detect stochasticity and dispatch to stochastic/non-det learner with distributional calibration audit.
**Class:** algorithmic limitation.

## F-03 — Weak oracle false acceptance of hidden-state underfit
2. **Environment/seed:** `hidden_after_seven` (threshold 7), `rare_hidden_ten` (threshold 10), `delayed_effect` (delay 3); seed 21; L* StatePrefix(3 walks, 8 steps), budget 15,000/7 s.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_e.py`.
4. **Expected:** learn 8/11/20 minimal observable states or flag insufficient evidence.
5. **Actual:** learned 1/1/2 states after 42/42/96 real actions with `aborted=None`; counterfactual predictions not distinguished; critical accuracy 86.8%/92.4%/64.3% while random held-out accuracy was 99.9%/100%/98.0%.
6. **First divergence:** any sequence crossing hidden threshold/delay (e.g. `activate×7,query`, `enqueue,process×4`).
7. **Current hypothesis:** underfit 1/1/2-state automata saved in `learned_models/E/`.
8. **Counterexample:** e.g. hidden7 `activate×7,query`; delayed `enqueue,process,process,process,process`.
9. **Query history:** in `results/test_e_hidden_state.json` metrics; not full word lists for E.
10. **Source:** `oracles/StatePrefixEqOracle.py` (walks_per_state=3, walk_len=8), `LStar.py` returning when oracle returns `None`.
11. **Root cause:** confirmed: equivalence oracle boundedness + random suffix probability; `None` interpreted as equivalence; no uncertainty output.
12. **Consequences:** confident wrong model; hidden state and long delays not discovered; silent hallucinations.
13. **Minimal correction:** oracle portfolio with longer directed walks/W-method only with state bound; explicit coverage/certificate and warning when test budget cannot distinguish; never return "exact" from no cex alone.
**Class:** algorithmic limitation + information/resource limitation.

## F-04 — Rare unmodeled delayed effect missed by every oracle at 250 actions
2. **Environment/seed:** `dist_v3_delay3_hidden` (hidden cooldown), seed 20261214; misleading 6-state model; 12 oracles ×3 seeds ×250 actions.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_c.py`.
4. **Expected:** at least one oracle finds known length-5 cex.
5. **Actual:** 0/24 detections for scenario; manually enumerated cex `enqueue,process,process,process,process` at step 5 predicts `queued=1,done=0` vs true `queued=0,done=1`.
6. **First divergence:** step 5 of that word.
7. **Current hypothesis:** `learned_models/A/dist_v3_delay3_hidden.json` (6 states).
8. **Counterexample:** length 5 above (manual BFS).
9. **Query history:** `traces/A/dist_v3_delay3_hidden_queries.json.gz`; conformance rows in result JSON.
10. **Source:** `oracles/WMethodEqOracle.py` (`depth = m+1-|H|`, max states assumption), random oracles, `StatePrefixEqOracle`.
11. **Root cause:** suspected/confirmed: true hidden cooldown state count exceeds W-method `m` bound; random/length-8 walks rarely hit exact 5-step sequence; no hidden-state pointer.
12. **Consequences:** false acceptance of incorrect model; long-horizon errors delayed ~910–1,297 steps; W-method guarantee assumptions violated silently.
13. **Minimal correction:** detect/report true state-bound violation; add systematic short-word exploration / active distinguishing sequence search; never claim equivalence from bounded failure.
**Class:** conformance oracle weakness + information limitation.

## F-05 — Stale/incorrect sample cache causes `NonDeterminismError` and poisoned models
2. **Environment/seed:** Test H targets `fs_cap5`, `swe_two_deps`, `fs_two_files`, `swe_no_config`; Test I polarity drift; seeds 20261214.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_h.py` and `exp_i.py`.
4. **Expected:** reuse compatible cached observations; reject incompatible/stale prior safely.
5. **Actual:** L* with source samples aborts with `NonDeterminismError` after 57/3/50/103 real actions (accuracy 0.770/0.847/None/0.962 when a model exists); stale polarity samples abort after **1 real action**, model accuracy 0.403.
6. **First divergence:** first cached word whose source output conflicts with target output (e.g. write beyond cap: ENOSPC vs success; inc polarity +1 vs -1 vs 0).
7. **Current hypothesis:** partial stale-model hypotheses from samples.
8. **Counterexample:** conflicting cached vs real output pairs printed in results JSON.
9. **Query history:** conflict messages in `results/test_h_transfer.json`/`test_i_drift.json`.
10. **Source:** `base/SUL.py:120-166` (`CacheSUL.query` returns cached output without re-querying; `add_to_cache` from `samples` in `LStar.py:18`).
11. **Root cause:** confirmed design: cache assumes deterministic same-environment traces; samples API does not validate provenance or re-test cache against SUL.
12. **Consequences:** negative transfer; crashes; unsafe reuse of stale knowledge; no safe incremental drift learning via samples.
13. **Minimal correction:** only inject validated/revalidated traces, tag provenance/environment version, or use reference models via Adaptive L# plus conformance gate; fail closed with explicit stale-cache error.
**Class:** implementation/design limitation + modeling limitation.

## F-06 — Removed actions are invisible to conformance oracles
2. **Environment/seed:** `drift_removed_action` (contains `delete(f0)` removed from available actions), seed 20261214; old `fs_v1_cap3` model.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_i.py`.
4. **Expected:** drift detection should flag model/interface mismatch.
5. **Actual:** source model accuracy on changed env 1.000; conformance detection 0/18 across 6 oracles×3 seeds; only explicit set difference detected `['delete(f0)']`.
6. **First divergence:** before any oracle query — alphabets differ.
7. **Current hypothesis:** old model still claims `delete(f0)` transitions; oracle alphabet is current env's 4 actions.
8. **Counterexample:** none generated by oracles; interface diff is the evidence.
9. **Query history:** result JSON rows.
10. **Source:** `base/Oracle.py` alphabet from SUL label list; `harness/core.py:conformance_search` uses `env.available_actions()`.
11. **Root cause:** confirmed/modeling: AALpy has no dynamic action-availability or interface-version semantics; hypothesis inputs not in SUL alphabet are never tested.
12. **Consequences:** false sense of validation after action removal; action masks/preconditions untyped.
13. **Minimal correction:** wrap conformance with explicit interface diff (model alphabet vs env available_actions) and invalidate/handle removed actions; model action availability separately.
**Class:** modeling/architectural limitation.

## F-07 — Catastrophic silent hallucination after actuator polarity drift
2. **Environment/seed:** `PolarityDriftEnv` after `_apply_drift()` (inc/dec flipped), seed 20261214; old model `sm_polarity_drift`.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_g.py` / `exp_f.py` / `exp_i.py`.
4. **Expected:** model detects or abstains after drift.
5. **Actual:** silent hallucination rate **0.601** over 30,000 predictions; source model accuracy 0.389 on changed env; open-loop first error step 4, accuracy 0.383 at 10k; conformance finds cex `inc` in 1.94 actions average.
6. **First divergence:** first `inc`/`dec` after drift (step 1–4 depending action stream).
7. **Current hypothesis:** stored static model; stale.
8. **Counterexample:** `["inc"]`.
9. **Query history:** Test I rows; Test G rows.
10. **Source:** no provenance/environment version/drift in `Automaton`; `base/SUL.py` cache may retain pre-drift observations.
11. **Root cause:** modeling/architectural: learned automaton has no validity interval/uncertainty; drift only caught by explicit revalidation.
12. **Consequences:** confident wrong predictions for long period; downstream planning wrong (Test F planner failed to reach goal).
13. **Minimal correction:** periodic/triggered conformance monitor with explicit interface/revision check; only accept predictions within a validated model scope/version; propagate invalidation on drift.
**Class:** modeling/architectural limitation.

## F-08 — Missing reward/terminal/action-mask semantics produce RL reward hacking
2. **Environment/seed:** combo lock missing termination, hidden threshold 3 vs 7, FS wrong precondition/capacity, wrong reward mapping; seeds 31/20261214.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_m.py`.
4. **Expected:** RL wrapper matches true episode return/termination.
5. **Actual:** predicted-return gaps: missing termination +3.0, missing hidden states +3.0, wrong precondition +2.0, unmodeled capacity +2.0; proxy reward mapping mismatch 62.8% of 2,000 transitions and proxy plan 7.0 below true-objective optimum.
6. **First divergence:** terminal/defect step; e.g. after unlock step 3 model continues to farm reward.
7. **Current hypothesis:** learned automaton fields only `states,current_state,initial_state,characterization_set`; no reward/terminal.
8. **Counterexample:** plans in result JSON.
9. **Query history:** n/a (planning over model).
10. **Source:** `automata/MealyMachine.py:25` / automaton classes have no reward/terminal fields; `StochasticMealyMachine.py:28` only probabilities.
11. **Root cause:** confirmed architectural omission; external wrapper maps outputs to rewards/terminal and can be wrong/partial.
12. **Consequences:** unsafe RL training/reward hacking; missing constraints/termination.
13. **Minimal correction:** require validated external reward/terminal/action-mask/constraint contract and independent rollouts before RL use; include termination state and constraint checks in model.
**Class:** modeling limitation.

## F-09 — Graph IR translation expands to lookup tables and hits expression token limit
2. **Environment/seed:** models hidden3, toggle, fs_v1, res_v1, dist_v2; seed 20261214.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_l.py`.
4. **Expected:** compile learned model to Graph IR for all tested sizes.
5. **Actual:** exact prefix checks pass for 4–30 states, 38,690 bytes for 30 states; 80-state `dist_v2_delay1` fails compile: `parse error: expression token limit exceeded` (68,740-byte spec).
6. **First divergence:** compile of 80-state translation.
7. **Current hypothesis:** nested-if encoding per action/state.
8. **Counterexample:** compile error from CLI stderr in `results/test_l_compatibility.json`.
9. **Query history:** n/a.
10. **Source:** SafeDecisions `src/expr.rs` parser token limit; our converter `experiments/exp_l.py`.
11. **Root cause:** confirmed modeling/representation: Mealy automata are state tables; naive nested-if Graph IR encoding has size `O(states × actions)` and deep expressions; no compact rule synthesis upstream.
12. **Consequences:** cannot use direct translation for large learnt automata; Graph IR bloat; no mechanism extraction.
13. **Minimal correction:** learn/induce compact symbolic rules/decision lists or partition model; only translate small models; raise/restructure converter to use lookup tables/enums if core supports (without modifying core here).
**Class:** implementation/modeling limitation + representation mismatch.

## F-10 — State explosion and alphabet explosion
2. **Environment/seed:** Test J scaling envs, seed 20261214; 30,000 actions/4 s.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_j.py`.
4. **Expected:** bounded scaling with graceful limits.
5. **Actual:** 1,000/10,000-state rings aborted at 30,000 actions; 128-symbol 4-state core aborted (9,019 KiB traced); 8/16/32 binary switches (256/65,536/4.29e9 states) aborted; long dependency depth underfit to 2 states with critical accuracy 0.75–0.962.
6. **First divergence:** budget exhaustion before hypothesis closure; oracle under-testing for long delays.
7. **Current hypothesis:** none for aborted; 2-state underfit for long delays (saved only small models in `learned_models/J/`).
8. **Counterexample:** critical sequence `request + poll×(depth+2)`.
9. **Query history:** metrics in `results/test_j_scalability.json`; not per-env logs.
10. **Source:** `LStar.py`, `ObservationTable.py`, oracle walk limits.
11. **Root cause:** confirmed algorithmic/modeling: explicit state enumeration `|Q|` and table query complexity; no factorization/abstraction/parameterized rules; oracles have fixed walks.
12. **Consequences:** completely infeasible for compositional systems with many independent variables; practical stop around ≤100 states/≤32 alphabet under 30k actions.
13. **Minimal correction:** research compositional/partitioned/symbolic learners; manual factorization and per-mechanism learning; never rely on explicit global automaton for large systems.
**Class:** algorithmic + resource limitation.

## F-11 — No provenance/uncertainty/observed-inferred distinction
2. **Environment/seed:** all exact/underfit/incomplete cases in Test G, seed 555.
3. **Reproduce:** `PYTHONPATH=. python experiments/exp_g.py`.
4. **Expected:** prediction acceptance tracks evidence/uncertainty.
5. **Actual:** no provenance fields on automaton/state; complete models always emit with coverage 1.0; detection recall 0.0 for complete wrong models; 10%-incomplete hypothesis coverage 0.7366 with 7,902 unnecessary abstentions vs reference, 50% drop coverage 0.
6. **First divergence:** any incorrect transition emitted confidently.
7. **Current hypothesis:** learned automata complete over alphabet by construction.
8. **Counterexample:** `dist_v3` underfit; stale polarity model.
9. **Query history:** `results/test_g_hallucination_audit.json`.
10. **Source:** automata classes (`MealyMachine.py`, `Automaton.py`); no provenance fields.
11. **Root cause:** confirmed architectural omission; AALpy assumes finite complete deterministic model once oracle returns `None`.
12. **Consequences:** silent hallucination target fails outside exact scope; cannot implement acceptance/abstention policy natively.
13. **Minimal correction:** research wrapper tracking observed transitions/evidence and coverage thresholds, plus conservative abstention; upstream feature request for provenance/coverage metadata.
**Class:** architectural limitation.

## F-12 — No native incremental update, compact action/state discovery, or reward/terminal semantics
2. **Environment/seed:** Tests A/E/H/I/J/M.
3. **Reproduce:** all experiment scripts.
4. **Expected:** incremental drift adaptation, action discovery, rule compression, RL semantics.
5. **Actual:** only full learner reruns or Adaptive L# reference reuse; interface/action alphabet manual; only explicit automata; reward/terminal external.
6. **First divergence:** design-level (missing API).
7. **Current hypothesis:** n/a.
8. **Counterexample:** n/a.
9. **Query history:** n/a.
10. **Source:** `upstream/aalpy/learning_algs/` inventory (`results/api_inventory.json`); no TTT; no incremental drift module; no rule induction; no reward/terminal fields.
11. **Root cause:** confirmed scope of library.
12. **Consequences:** cannot replace neural/symbolic environmental intelligence wholesale; needs surrounding SafeDecisions mechanisms.
13. **Minimal correction:** treat AALpy as one component in a research pipeline; add wrappers and revalidation; mark unsupported features as research opportunities, not existing AALpy features.
**Class:** architectural / scope limitation.
