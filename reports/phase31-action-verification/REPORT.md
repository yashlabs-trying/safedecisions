# Phase 31 — Verify When an Action Rule Transfers Across Histories: Report

## 1. Fresh-world comparison (primary table)
Fresh420 unseen seed `phase31-action-verification-fresh-v1`; two sealed open-loop trajectories/world, 80-step and1000-step; all arms start from the same frozen top84 candidate per world except Strict Replay100. **Primary success requires all three: ≤100 real actions/world, 80-step coverage ≥ Strict Replay, and lower wrong-answer rate at predeclared matched coverage.** None satisfies all three.

| Fresh420 arm | 80 ans | 80 wrong | 80 error | 80 cov | Exact80 | Exact1000 | False appr.* | Correct appr.* | Refusals/UNKNOWN* | Actions mean/max | Primary |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Frozen Strict Replay100 | 24,455 | 454 | 1.86% | 36.39% | 102/420 | 89 | n/a (emitted wrong454) | n/a | 241 UNKNOWN | 100/100 | baseline |
| Frozen top candidate84 | 51,040 | 2,797 | 5.48% | 75.95% | 88/420 | 66 | 252 (audit INCORRECT) | 66 | 101 NO_MODEL | 84/84 | no |
| Phase30 adaptive84+16 | 27,040 | 1,220 | 4.51% | 40.24% | 82/420 | 66 | 102 | 66 | 101 NO_MODEL | 92.05/100 | no |
| Phase31 sequential + Phase30 approval | 26,880 | 1,210 | 4.50% | 40.00% | 82/420 | 66 | 101 | 66 | 101 NO_MODEL | 92.06/100 | no |
| Phase31 claims on Phase30 recorded probes | 13,574 | 559 | 4.12% | 20.20% | 3/420 | 1 | 102† | 66 | 101 NO_MODEL | 92.05/100 | no |
| **Full Phase31 sequential + action claims** | **13,487** | **558** | **4.14%** | **20.07%** | **3/420** | **1** | **101** | **66** | **101 NO_MODEL** | **92.06/100** | **no** |
| Exact-history gate (reference) | 3,188 | 0 | 0.00% | 4.74% | 0/420 | 0 | same candidate verdicts as full | 66 | 101 NO_MODEL | 92.06/100 | no |
*Candidate-level approvals vs post-run independent audit: full/Phase30 passed candidates with audit INCORRECT are false approvals, audit CORRECT are correct approvals, audit UNRESOLVED1; REFUTED151 full (150 Phase30) all audit-INCORRECT; rejected correct0. Strict/top84 approval counts are relative to top84 audit and not strict's own model; emitted wrong counts are directly measured. †Claims arm shares candidate verdicts with Phase30 (same probes), hence same candidate false approvals; its per-action claims reduce emitted wrong steps.
All arms action total≤100 (`budget_leq100=true`); fresh verification mean8.052 actions (Phase30) and8.057 (sequential); mean total actions92.05 incl84 learning; exact gate uses same sequential probes/verdicts. Matched-coverage paired bootstrap (4,000 resamples, seed303030, 95% CI; positive = worse than Strict):
| Fresh matched80 | Matched worlds | Matched steps | Arm wrong | Strict wrong | Arm−Strict pp | 95% CI |
|---|---:|---:|---:|---:|---:|---|
| top84 | 174 | 23,720 | 805 | 454 | +1.48 | [+0.89,+1.90] |
| Phase30 adaptive | 111 | 15,950 | 493 | 354 | +0.87 | [+0.40,+1.51] |
| Sequential + Phase30 approval | 110 | 15,869 | 493 | 354 | +0.88 | [+0.40,+1.52] |
| Claims on Phase30 probes | 111 | 7,595 | 360 | 347 | +0.17 | [+0.03,+0.49] |
| Full Phase31 | 110 | 7,512 | 360 | 347 | +0.17 | [+0.03,+0.50] |
| Exact gate | 110 | 2,088 | 0 | 0 | 0.00 | [0,0] |
Every non-exact interval excludes zero with positive sign (worse than Strict); exact ties at0 but coverage is only4.74% vs Strict36.39%. **Primary-win result: all arms false.** Exact gate has lower error but fails coverage; full/claims fail coverage and matched error.

## 2. Historical regression and development selection
- Historical840 Strict Replay reproduced exactly in dev and final: **816 wrong /45,743 answered /186 exact80**; no discrepancy.
- Development used historical840 + Phase30 new420. Grouping policies implemented: `obs`, `suffix1`, `suffix2`, `state`, hierarchical combinations. Dev full comparisons of `suffix1` vs `state`: historical state cov23.28%/err3.98% vs suffix1 cov10.21%/err3.94%; Phase30-new state cov24.86%/err5.66% vs suffix1 cov10.89%/err7.06%. `state` (candidate frozen state before action) was frozen because it dominates coverage with comparable/lower fresh-transfer risk on dev; min_support=1, single-action immediate-output claims. Final historical840 (state): Strict816/45,743/186; Phase30 adaptive cov43.57%/err3.81%; full Phase31 cov23.29%/err3.98%, matched-vs-Strict +0.19pp CI[−0.06,+0.57] (interval includes0: **inconclusive** on historical matched error; coverage far below Strict).
- Probe/candidate hash check on every fresh world: Phase30 adaptive and claims-on-Phase30-probes share identical probe digests; sequential, full, and exact share identical sequential probe digests; all verifier arms use the same frozen candidate version per world. Therefore any difference between C/E is approval policy on identical evidence, and D/F/G is approval policy on identical sequential evidence.

## 3. Separate verdicts
- **Sequential probing alone (Phase31 sequential + Phase30 whole-model approval): NO WIN.** Fresh caught151 vs Phase30's150 audited wrong candidates, passed101 vs102; emitted1,210 vs1,220 wrong (coverage40.00% vs40.24%, error4.50% vs4.51%); historical catch/count identical (276/221). The one-world evidence gain is real but tiny; matched-vs-Strict remains +0.88pp CI[+0.40,+1.52] (worse), so it does not beat Strict or meet primary. It purely isolates better experiment choice: slight efficiency/catch improvement, not enough to close the gap.
- **Action-specific approval alone (Phase31 claims on Phase30 recorded probes): NO WIN.** On identical Phase30 evidence, per-action candidate-state claims cut coverage40.24%→20.20%, emitted wrong1,220→559 (error4.51%→4.12%; tested histories0 wrong; exact gate0 wrong at4.74% coverage). It halves emitted errors but still has false approvals (102 candidates) and untested-history errors5.39% at80; matched error vs Strict remains +0.17pp CI[+0.03,+0.49] (worse) and coverage is far below Strict. No primary win.
- **Combined full Phase31: NO WIN.** Sequential evidence + candidate-state action claims emits558 wrong/13,487 answered (4.14%) at20.07% coverage, exact80 3/420; catches151/252 audited wrong, passes101 wrong, rejects0 correct; matched-vs-Strict +0.17pp CI[+0.03,+0.50] (worse), coverage below Strict; budget≤100. Combined is essentially equal to claims-alone on outcomes (1 fewer caught miss/error) and does not satisfy primary. Conservative exact-history gate: zero observed errors at4.74% coverage; refuses all previously untested histories; coverage cost is too high.

## 4. Previously untested histories and error segments (fresh)
Transfer breakdown at80 (untested = exact `(action history, action)` not in that arm's learning+verification evidence ledger):
| Arm | Untested answered | Untested wrong | Untested error | Tested answered/wrong |
|---|---:|---:|---:|---:|
| Strict Replay100 | 21,167 | 454 | 2.14% | 3,288 / 0 |
| top84 | 45,188 | 2,797 | 6.19% | 5,852 / 0 |
| Phase30 adaptive | 23,833 | 1,220 | 5.12% | 3,207 / 0 |
| Sequential + Phase30 approval | 23,692 | 1,210 | 5.11% | 3,188 / 0 |
| Claims on Phase30 probes | 10,367 | 559 | 5.39% | 3,207 / 0 |
| Full Phase31 | 10,299 | 558 | 5.42% | 3,188 / 0 |
| Exact gate | 0 | 0 | — (refused) | 3,188 / 0 |
At1000 steps untested errors: Strict1.45% (253,847 ans), Phase302? see JSON (334,793 ans,19,532 wrong,5.83%), full55,071 ans/3,692 wrong=6.70%, claims55,297/3,693=6.68%, exact0. Every arm has zero wrong answers on previously tested histories; all errors occur when transferring to previously unseen histories. Segment errors at1000 steps (answered/wrong): full Phase31 steps1–10 2,607/8 (0.31%), 11–80 10,880/550 (5.06%), 81–1000 44,772/3,134 (7.00%); Phase30 adaptive 3,380/25 (0.74%), 23,660/1,195 (5.05%), 310,960/18,312 (5.89%); Strict 3,464/2 (0.06%), 20,991/452 (2.15%), 232,680/3,230 (1.39%); top84 6,380/131 (2.05%), 44,660/2,666 (5.97%), 586,960/47,371 (8.07%). Action-specific claims suppress early errors (0.31%) but do not stop mid/late untested compounding (5–7%). Exact reference has0 errors only through tested prefixes and stops.

## 5. Separately scored structurally new families
Fresh challenge set: 40 worlds, 20 each of `token_ledger` and `residue_gate` (see `raw/final/manifest.json`). `token_ledger`: hidden ledger h/bit j with add/subtract b, reset, double+offset/reset-bit and threshold output on (h+j) mod k; nonlinear multiplication/reset/flag coupling absent from Phase28 families. `residue_gate`: hidden h/j with conditional j update at h mod b=0, toggles/increments, add-k, decrement and threshold-gated output; conditional-residue state machine absent from development. Results: Strict Replay strict-gate UNKNOWN on all40 (no emitted predictions); top84 provisional on5 worlds,800 answered/136 wrong (17.0%, no exact); every verifier arm **REFUTED all5 available audited-wrong candidates** within≤16 actions (`VERIFIER_CAUGHT=5/5`, passed wrong0, rejected correct0), 35 worlds NO_MODEL. Verifier coverage on this challenge set is0 because no candidate passed; no falses emitted; primary comparison cannot be won/assessed (Strict coverage also0). This shows sequential/action checks generalize to structurally new families for rejection, but learner discovery remains bottleneck (35/40 no model).

## 6. Failure categories, replayable traces and three-question audit
All in `traces/failure_traces.json` (one representative record + counts), `traces/stack_bda_regression.json`, `raw/sqlite_immediate.json`, `raw/sqlite_deferred.json`.
- **Sequential catches Phase30 misses:1 world** (trace01). Reachable within budget? Yes, selected and executed by sequential; why other? Phase30 ranked another first and ran out/ordered differently; decisive evidence? Witness saved, all claims revoked; Phase31 exact/full refuse; Phase30 unscoped would have emitted.
- **Phase30 catches sequential misses:0 fresh** (trace02 count0; historical also0; sequential never loses a Phase30 catch on fresh and gains1). If present elsewhere, question answers recorded by trace structure: distinguishing probe may be reachable but deprioritized; approval allows only with no decisive evidence.
- **Both verifiers pass known-wrong:101 worlds** (trace03). Reachable? Independent reachable-pair audit finds a mismatch within state/time cap; sometimes executable in≤16 remaining actions if selected, sometimes pool/budget misses; why chose other? exploration spent on disagreement/collision/coverage probes, not the hidden-state boundary; decisive evidence? none in ledger; approval rule **candidate-state action claim** approves unseen histories sharing candidate memory/obs even when environment hidden state differs; split/extra-history challenge would be required before broader approval.
- **Full Phase31 emits wrong on untested histories:36 worlds** (trace04; 558 wrong/13,487 answered). Decisive evidence reachable via audit for known-wrong candidates but not executed; verifier chose other probes or budget ran out; approval rule allowed transfer from supported candidate-state claim to a history not in evidence. Would need executed multi-action/reset/hidden-token probe on an additional history separating the group; exact gate blocks all such transfer at severe coverage cost.
- **Audit UNRESOLVED:1 fresh world** (trace05; cap/time) — correctness unknown, not counted as error/success. New families have0 unresolved.
- **NO_MODEL/no top candidate at84:101 fresh worlds** (trace06; 35/40 new families): upstream learner bottleneck; verifier UNKNOWN; Strict covers some at100.
- **New-family verifier rejects:5/5 wrong candidates** (trace07): no false approvals/emissions; 35 no candidate; cannot test transfer.
- **Exact-history gate** (trace08):0 wrong at4.74% coverage; refuses all untested; conservative reference.
- **Shared-hash check** (trace09): all shared probe/candidate hashes match (true/true; 293 candidate versions among420 worlds).

## 7. Regression controls
- Stack `b→d→a`: frozen candidate predicts `(2,2,3)` vs truth `(2,2,1)`; Phase31 sequential verifier REFUTED within ≤16 actions (counterexample in trace uses sequence `(3,1,0)` with predicted1/observed3; bda mismatch independently recorded). Unit test passes.
- Live SQLite immediate hidden-token: `grant` vs `ping` both READY(0); frozen predicts `consume`0 for both; `grant` consumes→1 vs ping0; REFUTED (`raw/sqlite_immediate.json`).
- Live SQLite deferred regression (`raw/sqlite_deferred.json`): histories `grant`/`ping` both READY; `stage` outputs0 in both (immediate output agrees and a claim for `stage` may transfer); later `confirm` outputs1 for grant-staged vs0 for ping-staged, exposing hidden token; later action requires own claim and is refuted. Unit test passes.
- Unit tests `phase31.test_phase31`: 5 tests OK (deferred SQLite, stack regression, sequential/claim budget, default policy, new-family tick).

## 8. Most important finding (plain language) and recommendation
We could safely reuse a rule **only on histories directly exercised/tested**: every arm had zero wrong answers on tested histories, and exact-history approval kept zero wrong at4.74% coverage. We **could not safely reuse rules on previously unseen histories** with candidate-state grouping: untested predictions carried all errors (full5.42% untested at80 vs Strict2.14%), and101 known-wrong candidates passed all checks. The fooling cases are hidden-state mismatches that look identical to the candidate/current observation/state (deferred SQLite `stage` output OK then `confirm` differs; stack order/reset effects); per-action claims correctly refused to let a passed immediate output authorize the later action, but candidate-state equivalence still over-approved unseen histories where the environment's hidden state differed. What would have told them apart: a distinguishing multi-action sequence (1–3 actions, repeats/resets/token consume/confirm) executed on an additional history of the proposed group, with separate claims per action and no broader approval until that extra-history challenge passes. Phase31's sequential selection only slightly improved challenge catch (151 vs150); a 16-action budget is too small to validate every action/group, so **Phase31 does not win** (NO GO for primary goal). Recommended next step: budgeted sequential distinguishing search specifically over *unverified groups/actions* with mandatory additional-history validation before cross-history transfer, or keep exact-history gate for safety.
