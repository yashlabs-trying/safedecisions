# Root-Cause Failure Atlas (Independent V2)

Each entry gives environment/seed, reproduction, expected/actual, first divergence, missing/incorrect mechanism, evidence, why discovery/verification failed, responsible code, classification, and remediation.

## FQ-01 Hidden latent state (20/20 failures)

- **Env/seeds:** v2-hidd-070..089 (hidden_gate/hidden_resource/hidden_counter_effect/hidden_mode/hidden_delay, manifest seeds).
- **Reproduction:** `python3 qualification/evaluate_v2.py full --budget 250 --timeout 20`; records `v2-hidd-*`.
- **Expected:** visible observation state/reward/acceptance predicted with held-out accuracy.
- **Actual:** 0/20 construction success; many models status `SUPPORTED_WITHIN_SCOPE`, compiled; test failures from step 6–56 (e.g., hidden_gate step 56/8, hidden_resource step 11/36, hidden_mode step 6/7). Qualified accepted coverage 100%, accuracy 83.2%.
- **First divergence / missing mechanism:** hidden variable affects acceptance/effect; same visible state+action has multiple outcomes at different histories. Discovery fits spurious visible rules on limited visits; validation seeds don't hit contradicting history; `QualifiedSimulator` trusts `validated=True`.
- **Responsible code:** `phase17/model.py` (state variables are fixed visible tuple, no latent state/history), `phase17/learner.py` (no history features), `phase17/uncertainty.py` (validation flag not coverage/condition check).
- **Classification:** 2 (incorrect state abstraction), 3 (limited representation), 6 (hidden causal mechanism), 4 (hypothesis search coverage).
- **Remediation / regression:** latent-state discovery (OHCAM/local FSM), explicit UNKNOWN when observations non-Markovian, environment-level validation coverage; regression tests v2-hidd-* all fail honestly or ready when representation added.
- **Additional observations solve?** Potentially if full history features or active distinguishing experiments reveal hidden variable; fundamental if hidden state unobservable.

## FQ-02 Modular/nonlinear/unseen mechanisms

- **Env:** v2-unse-040..059 (mod_advance 0/5, square_nonlinear 2/5, rare_exception 4/5, delayed_visible 4/5, reversible_lock 5/5, stochastic 0/5).
- **Actual:** mod_advance models status SUPPORTED, compile 5/5, but fail at step 1–16 on state/reward or invariants; square fails at step 3/46 for 3/5; stochastic returns UNKNOWN (`contradictory observations`).
- **Root cause:** expression grammar/candidate generator lacks modulo/nonlinear self-multiplication/piecewise halo; transition functions outside regex/affine/decision-tree bounded class; stochastic nondeterminism is unrepresentable; `UNKNOWN` for stochastic is correct.
- **Responsible:** `phase17/learner.py:_simple_numeric_expressions/_fit_tree`, `model.py` derived/effect synthesis; `expr.py` has `%` evaluator but learner never generates modulo.
- **Classification:** 3 limited representation, 4 hypothesis search, 11 verification (validated flag accepted wrong modular/square rules).
- **Remediation:** extend bounded rule families (mod, x*x, piecewise), include counterexample-specific candidate generation; regression v2-unse kinds.

## FQ-03 Coupled counters/multi-entity resource composition

- **Env:** v2-unfa-020..037 coupled_counters 0/4 (one 20s timeout), entity_permissions 0/5 (familiar structure), threshold_alarm 1/4; examples first errors steps 3–67.
- **Actual:** models often SUPPORTED/compile (coupled 3/4, entity 5/5) but wrong on random held-out; timeout on v2-unfa-030.
- **Root cause:** exploration/context coverage and synthesis complexity over 8–10 variables with conditional resource/conservation/derived count; time limit too low; precondition/effect candidates fit sparse data (e.g., entity writes after 35 steps). Rule interaction not represented compositionally; candidate selection overfits.
- **Responsible:** `phase17/discovery.py` budget/time, `exploration.py` frontier limits, `learner.py` synthesis/trees, `model.py` derived detection; no compositional verifier.
- **Classification:** 4 hypothesis search failure, 5 inefficient experimentation, 7 rule composition, 12 computational scalability/time.
- **Remediation:** entity/parameter lifting, decomposition, more efficient synthesis/time, compositional constraints; regression coupled/entity.

## FQ-04 Real SQLite UNIQUE constraints and real git timeout

- **Env:** v2-real-105..109 sqlite_unique 0/5; v2-real-118/119 git_real timeout.
- **Actual:** sqlite_unique status SUPPORTED/compile 5/5, first errors step 7–21 acceptance/state/reward; git discovery no actions (timeout 20s) because actual git subprocess rebuild per step too slow under evaluator snapshot semantics.
- **Root cause:** sqlite UNIQUE/trigger/state mapping interacts conditionally; learner fails to represent constraint relation/precondition across 3 items + audit trigger; git timeout is computational/evaluator actual-execution cost (real git rebuild per transition).
- **Responsible:** `learner.py` constraints/preconditions; benchmark actual-execution overhead (`bench_v2._step_git_real`) and discovery no time-aware stopping; not a semantic bug but performance/representation.
- **Classification:** 3 representation/4 hypothesis search for SQLite; 12 computational scalability for git.
- **Remediation:** relational/constraint rule primitives, persist actual software state rather than rebuild, bounded real-execution fixtures; regression with actual sqlite/git.

## FQ-05 False SAFE/RL verifier dependence

- **Env:** v2-fami-002 resource_gate validated corrupted precondition; 3000 unvalidated plans; rejected-state queries 715.
- **Actual:** unvalidated partial model yielded 0 false SAFE with 0% acceptance coverage (blanket UNKNOWN). Validated corrupted model yielded 100% false SAFE (715/715) when alternatives cleared. Observed wrong reward without verifier admitted; `admit_candidate_prediction` wrong reward accepted class2 without verifier; with verifier rejected; invalidation affected 1 dependent experience.
- **Root cause:** qualification uses self-attested `validated` boolean and no independent reality check; RL admission only checks values if caller passes verifier (and verifier schema does not necessarily verify acceptance when state unchanged).
- **Responsible:** `phase17/uncertainty.py:_rule_bad_reason/verify_plan_safe`, `phase17/rl.py:admit_simulated/admit_observed/admit_candidate_prediction`.
- **Classification:** 11 verification defect, 8 knowledge transfer/uncertainty? primary verification.
- **Remediation:** mandatory independent probe/verifier with acceptance/state/reward/terminal, validation tied to coverage and counterexamples, never treat flag as guarantee; API change required.

## FQ-06 Dynamic change / long-horizon late errors

- **Env:** dynamic_change category: step_change_hidden 0/5 UNKNOWN, trigger_rebind/version_threshold learned initially but open-loop errors at steps 8/29/61/74/474/684 in long-horizon; rare_exception step3636.
- **Actual:** initial resync success 10/15; long-horizon first error median127.5 among successes; drift detection works when model contradicts at observable step, but no automatic correction in discovery; hidden step change returns UNKNOWN contradiction in some runs.
- **Root cause:** rule/version boundary not represented; rare transition states outside validation; trigger_rebind mode changes late; no persistent revalidation/repair integrated.
- **Responsible:** `drift.py` separate; `discovery.py` no correction; `model.py` stationary assumption metadata.
- **Classification:** 6 hidden causal, 7 composition, 9 memory/versioning, 10 long-horizon error propagation, 11 verification.
- **Remediation:** integrate drift detection + versioned repair/persistent revalidation; active rare-boundary probing; regression longest-horizon.

## FQ-07 Planner/long-horizon evaluation limitation

- Greedy model-based planner on 12 successful V2 envs produced 80-step complete only 3/12; 9 stalled before 80 steps because all model actions rejected/stuck or irreversible one-way; planner uses model reward only. Classify 5/7; need goal/action space support; not a model fidelity failure per se.

## Ranking of weaknesses by API V1 impact

1. Hidden/latent state & partial observation (2,3,6) — hard blocker for general environments.
2. Representation expressiveness (modulo/nonlinear/relational constraints) (3,4).
3. Verification overconfidence/false SAFE and verifier contract (11).
4. Missing persistent memory/transfer (9/8) — blocks API knowledge accumulation target.
5. Long-horizon rare composition/dynamic correction (7,10) and scalability/timeouts (12).
