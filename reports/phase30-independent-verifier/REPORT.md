# Phase 30 — Independent Verifier for SafeDecisions: Report

## Question and design
Can independent real-environment challenges reduce wrong predictions while preserving useful coverage under a 100-action budget? The frozen Phase28 learner (`74907db`, mode `replay`, action_budget 84 for candidate arms, 100 for Strict Replay baseline) was left unmodified. The new verifier is a second program sharing an isolated environment instance only through public action labels, observations, opaque snapshot tokens and the evidence ledger; it records frozen candidate predictions before each challenge, selects experiments, executes real transitions (charged), and issues `REFUTED` / `PASSED_TESTS` / `UNKNOWN` for a candidate version/behavior with saved counterexamples. It never receives generator IDs/families/hidden state/evaluation tapes.

## Verifier components
- **Frozen candidate:** `PredictionModel` at 84 learning actions wrapped as `FrozenCandidate` with descriptor hash version, cached state predictions and scoped rollouts. Alternative learner-returned descriptors (up to3) are decoded only to score hypothesis disagreement; no truth access.
- **Environment interface:** `IsolatedEnv` — branching snapshot tree over real `worlds.tick`; `initial`, `labels`, `observe_state`, `try_step`, `snapshot`/`restore` via public node tokens (restore/snapshot free), evidence ledger of histories/observations/snapshots; total real actions ≤100.
- **Challenge generation and selection:** fixed verifier uses a fixed equal-observation history pair and one fixed 8-action suffix `b,d,a,c,b,d,a,c` from each snapshot (up to16 actions). Adaptive verifier generates 373–~400 candidate challenges per world from same-observation history pairs (up to4 pairs), all length1–2 suffixes, all 3-action permutations including `b,d,a`, repetition/boundary patterns `a,a,b`/`a,b,b`, initial-state length1–4 probes, repeated actions 4/5/8 and alternating resets; predicts every candidate trace before spending actions; ranks by expected alternative-candidate disagreement per action, collision same-prediction risk, novelty/unexplored first edges, structural order/repetition/reverse diversity, and an explicit all-candidates-agree probe floor. It reuses already-known path prefixes from the evidence ledger for free and executes only missing transitions. Deterministic; no outcome-based tuning after freeze.
- **Approval policies:** (a) `inexact/unscoped` fixed/adaptive: if candidate is not REFUTED, emit full candidate open-loop rollout; if REFUTED, revoke and emit nothing. (b) **Exact-history scope:** approve only matched `(exact action history, action)` pairs from learning+verification ledger edges; runtime emits only while the tape prefix is exactly a tested path from initial, else UNKNOWN. (c) **Generalized scope:** approve only matched `(frozen candidate model state=(obs,memory), action)` keys; runtime permits reuse across histories the candidate considers equivalent (same model state), else UNKNOWN. On REFUTED all approvals for that candidate version are revoked. Approvals carry model version, histories, actions, expected/observed outputs and source (learning vs verification).
- **Unit/live evidence:** stack regression world (`b9f9b6232d8a8658053e`): candidate after84 predicts `b,d,a → [2,2,3]`, environment returns `[2,2,1]`; adaptive verifier refutes with counterexample predicted3/observed1 at step2. Live SQLite test uses real SQLite schema/tables/serialize snapshots: histories `grant` vs `ping` both show READY(0), hidden token table differs, same `consume` yields CONSUMED(1) vs READY(0) and refutes visible-only prediction0. Full traces in `traces/stack_bda_regression.json`, `raw/sqlite_live_test.json`.

## Fair experiment arms (all ≤100 real actions/world)
Strict Replay100; top candidate84 (no verification); fixed verifier84+16; adaptive verifier84+16; adaptive+exact-history approval; adaptive+generalized approval; oracle not used in autonomous scoring. Verification actions counted actual new transitions; fixed mean11.24 new actions (new suite) because it stops on early refutation, adaptive9.01 (budget ≤16; reuses known paths freely). Historical840 = Phase28 `fresh`420+`repeat`420; new420 generated after freezing code/seed `phase30-independent-verifier-new-seed-v1`, zero signature overlap with historical840 (200 level9+ novel-family instances +220 levels6–8; family generators already existed in Phase28, **no brand-new family generator** was added; report distinguishes old vs novel-family instances via manifest).

## Results — historical840 and new420 (two sealed trajectories per world; 80-step primary)
| Suite | Arm | Exact80 | Answered80 | Wrong80 | Coverage80 | Error80 among answered | Verification actions mean |
|---|---|---:|---:|---:|---:|---:|---:|
| Historical840 | Strict Replay100 | 186/840 | 45,743 | 816 | 34.04% | 1.78% | 0 |
| Historical840 | Top candidate84 | 211 | 102,880 | 4,668 | 76.55% | 4.54% | 0 |
| Historical840 | Fixed84+16 | 204 | 77,440 | 3,023 | 57.62% | 3.90% | 11.12 |
| Historical840 | Adaptive84+16 | 195 | 58,560 | 2,233 | 43.57% | 3.81% | 8.95 |
| Historical840 | Adaptive+exact scope | 0 | 7,003 | 0 | 5.21% | 0.00% | 8.95 |
| Historical840 | Adaptive+generalized scope | 13 | 31,288 | 1,246 | 23.28% | 3.98% | 8.95 |
| New420 | Strict Replay100 | 96/420 | 23,680 | 452 | 35.24% | 1.91% | 0 |
| New420 | Top candidate84 | 106 | 51,840 | 2,925 | 77.14% | 5.64% | 0 |
| New420 | Fixed84+16 | 99 | 39,360 | 2,160 | 58.57% | 5.49% | 11.24 |
| New420 | Adaptive84+16 | 95 | 30,560 | 1,666 | 45.48% | 5.45% | 9.01 |
| New420 | Adaptive+exact scope | 0 | 3,660 | 0 | 5.45% | 0.00% | 9.01 |
| New420 | Adaptive+generalized scope | 3 | 16,706 | 945 | 24.86% | 5.66% | 9.01 |
1000-step totals and exact counts are in `analysis.json`; e.g., new Strict exact83/420, error1.52% among249,808 answered; Top84 exact71/420, error7.89% among648,000; Adaptive exact71, error6.51% among382,000; generalized exact0, error7.85% among83,523. All arm action totals ≤100 (`budget_leq100=true`).

### Matched-coverage comparison vs Strict Replay (predeclared common-prefix rule; bootstrap 95% CI across worlds)
| New suite 80 steps | Matched worlds | Matched answered | Arm wrong | Strict wrong | Arm − Strict error (pp) | Bootstrap95% CI |
|---|---:|---:|---:|---:|---:|---|
| Top84 | 164 | 22,797 | 641 | 452 | +0.83 | [+0.49,+1.11] |
| Fixed84+16 | 136 | 19,449 | 562 | 446 | +0.60 | [+0.33,+0.92] |
| Adaptive84+16 | 116 | 16,793 | 497 | 445 | +0.31 | [+0.12,+0.58] |
| Adaptive+exact | 116 | 2,226 | 0 | 0 | 0.00 | [0.00,0.00] |
| Adaptive+generalized | 116 | 8,744 | 457 | 443 | +0.16 | [0.00,+0.42] |
Historical matched results are also all ≥Strict: fixed +0.42pp [+0.24,+0.66], adaptive +0.41pp [+0.15,+0.77], generalized +0.19pp [−0.06,+0.57], exact 0 at only4,039 matched steps.

**Primary-win check: NOT MET.** No arm has lower 80-step error than frozen Strict Replay on the new suite while also preserving at least Strict coverage (35.24%) and the 100-action budget. Strict Replay has both lower error (1.91% vs 5.45% adaptive/5.49% fixed/5.64% top84) and better exact80 (96 vs95/99/106). Fixed/adaptive have higher coverage (58.6%/45.5%) but more errors; scoped exact has zero observed errors but coverage5.45% (below Strict and not useful), generalized intermediate coverage24.86% and error5.66%.

## Verifier catches vs independent behavioral audit
Independent reachable-pair BFS audit of frozen top84 candidate (cap20,000 states,0.20s): new420 = CORRECT71, INCORRECT250, NO_MODEL96, UNRESOLVED3; historical840 = CORRECT142, INCORRECT497, NO_MODEL197, UNRESOLVED4.
| Suite | Verifier arm | Wrong caught (REFUTED) | Wrong passed (PASSED_TESTS) | Correct rejected | Audit UNRESOLVED/NO_MODEL | Refuted total |
|---|---|---:|---:|---:|---:|---:|
| New420 | Fixed84+16 | 77 | 173 | 0 | 99 | 78 |
| New420 | Adaptive84+16 | **133** | **117** | 0 | 99 | 133 |
| Historical840 | Fixed84+16 | 159 | 338 | 0 | 201 | 159 |
| Historical840 | Adaptive84+16 | **276** | **221** | 0 | 201 | 277 |
Adaptive challenges catch substantially more wrong candidates than fixed (133 vs77 new; 276 vs159 historical) and reject no behaviorally correct candidate; adaptive refuted one more total historical model than audited wrong (a candidate whose audit was UNRESOLVED), explaining refuted total277 vs caught276. Scoped arms share the same adaptive verdict/refutations (approval policy changes only emissions). Remaining wrong passes are the core failure (117/250 wrong new; 221/497 historical).

## Failure categories (one replayable trace each in `traces/failure_traces.json`; counts from new420)
- **Adaptive catches what fixed misses — 72 worlds** (e.g., trace01). Evidence = adaptive selected challenge/counterexample; obtainable within actual budget: yes, adaptive did. Failure cause = fixed challenge choice/pair/suffix ceiling; approval not the issue.
- **Fixed catches what adaptive misses — 17 worlds** (trace02). Evidence = fixed challenge; adaptive's ranked pool/16-action budget didn't select it; cause challenge selection/bounded search.
- **Both verifiers pass known-wrong — 101 worlds** (trace03). Independent audit finds reachable mismatch; evidence exists but the verifier's bounded challenge pool/search/16-action budget didn't execute it. Could it be obtained within actual budget? Sometimes if selected, but not demonstrated by current adaptive selector; cause = choosing/covering wrong challenge and bounded access, not approval alone.
- **Adaptive passes wrong model that emits errors at80 — 95 worlds** (trace04). Same; scope exact would refuse emissions but coverage collapses to5.45%; generalized scope still errors5.66%.
- **Audit UNRESOLVED — 3 worlds** (trace05): state cap/time limit; correctness not established (not counted correct/wrong).
- **Scoped exact coverage cost — 191 passed worlds with fewer answered steps than unscoped** (trace06): exact-history approvals authorize only tested paths; generalized raises coverage but does not beat Strict error at matched coverage.
- **No candidate/NO_MODEL — 96 new worlds** (trace07): learner at84 produces no top candidate; verifier UNKNOWN; upstream discovery budget is bottleneck, not verification. (Some may recover at100 Strict Replay; Strict exact96 vs adaptive95 despite top84 missing96.)
Each trace record contains world dict, per-arm verdicts/status/80/1000, challenge logs/candidate audit where available.

## What improved, what still fails, single change strongest supported
**Improved:** adaptive challenge generation catches far more wrong candidates than the fixed verifier at lower average verification action cost (new 133 vs77; historical276 vs159; 9.0 vs11.2 actions); no correct candidate rejected; compact counterexamples/collision histories recorded; exact/generalized approval policy executes and enforces scope with zero observed errors under exact scope; frozen baseline reproduced exactly (historical Strict Replay 816 wrong at45,743 answered, exact186/840); unit tests pass including stack `b→d→a` and live SQLite hidden-token case.
**Still fails:** primary milestone is not met—errors are higher than Strict Replay at comparable/matched coverage on both historical and new suites; 117/250 known-wrong new candidates still pass adaptive tests; scoped approvals lose too much coverage (exact5.45%) or retain errors (generalized5.66% at24.86% coverage); exact80 does not exceed Strict; no-winner between fixed/adaptive on all error metrics; 96 new worlds have no candidate at84; independent audit has3 new/4 historical UNRESOLVED; no brand-new mechanism families were tested.
**Single change most strongly supported:** replace the bounded one-shot 16-action challenge pool with **budgeted active sequential distinguishing search targeted at the candidate's unverified reachable state-memory/action pairs and collision-history suffixes (using adaptive prefix reuse), plus approval scope tied to verified model-state/action classes rather than whole-model pass** — evidence: adaptive already catches72 cases fixed misses and fixed catches17 adaptive misses; 101 wrong candidates pass both with reachable audit mismatches; exact scope proves wrong emissions can be blocked but coverage is too low. This needs Phase31 testing; current Phase30 verdict is NO GO for primary goal.
