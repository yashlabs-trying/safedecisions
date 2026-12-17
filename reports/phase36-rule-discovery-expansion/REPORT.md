# Phase 36 — Expanding Rule Discovery for Worlds SafeDecisions Cannot Model

**Of the 152 targeted worlds, Phase 36 produced a candidate in 123, answered both full 80-step trajectories in 123, and got both trajectories exactly right in 102. Across all 840 worlds, it gained 135 exact80 worlds and lost 0. Coverage moved from 77.74% to 95.36%, and error moved from 1.67% to 1.36%.**

## 1. Baseline verified and diagnosis → expansion
Frozen Phase34 fixed840 baseline DB verified:840 unique IDs, manifest/impl/config hashes and selector 6f44642 match (`evidence/baseline_verification.json`); A arm in the new resumable run reproduced **533 exact80, 433 exact1000, 418 selected-correct, 187 no-candidate, 104,480 answered, 1,745 wrong, 77.7381% coverage, 1.6702% error**, max100 actions. Phase35 audit target152 no-matching empty worlds: affine_mix34, small_fsm26, conditional_read21, periodic_reset17, random_floor13, random_ceiling12, hysteresis12, timer7, reflect5, two_rates4, random_window1.

Diagnosis groups and extension chosen (no family routing/labels/hidden state/tape access in learner; all fit from tree evidence only):
- **Already expressible, search routing missed:** expression synthesizer (`phase28._expressions`) was only invoked under a gate; forcing it unconditionally yields consistent candidates on 50/152 target worlds with any candidate passing both80 on41 (hysteresis/random_ceiling/random_floor/random_window/reflect/timer). Arm B.
- **Existing primitives composed differently but missing output/order composition:** `gated_ctr` adds a fitted counter update plus action-gated threshold readout (covers conditional_read; e.g. 92 consistent survivors on sample, exact selected). `periodic_ctr` adds clock-crossing conditional value assignment with separate initial/reset values (covers periodic_reset; 1 survivor exact on sample). `affine_ctr` adds multiply-add/decrement/reset/increment counter with fitted bounds/threshold/action permutation (covers affine_mix; 1 survivor exact; coefficient roles explicitly fixed in sparse primitive set, documented search bound). New descriptor tags are decoded independently by `phase36/oracle.py`.
- **Not covered yet:** small_fsm26 and two_rates4 remain outside the expansion (no new FSM-table/double-counter primitive); remaining empty pools39/840 are dominated by these. This is the main unfinished capability.
Search bounds: gated n9–36,k1–8,b1–4 (483,840 candidates/world); affine n9–36,k1–8,M∈{2,3},C1–4, fixed role deltas−2/+3 (967,680); periodic K2–8,B1–4,C1–4,init_start/init_reset0–8 (217,728); max20,000 survivors/schema (no truncation hit); unconditional expression candidates capped2,000 retained. Fit times sample gated0.22s, periodic0.006s, affine0.10s; CPU per full world recorded; 0 timeouts, all actions≤100. Every new candidate is replayed on all tree edges before admission; incompatible candidates remain alongside Phase34 candidates for the frozen selector/elimination. No hand-coded family constructors or ID lookups; privileged audit used only for reporting.

## 2. Arms A–D (fixed840 primary A/D; B/C diagnostic on target152 identical frozen-A evidence)
| Arm | Scope | Produced candidate | Answered full80 | Exact80 | Exact1000 | Selected correct | Behaviorally correct available | Notes |
|---|---|---:|---:|---:|---:|---:|---|---|
| A Frozen Phase34 | fixed840 | 653 (pool>0) | 653 | 533 | 433 | 418 | — | baseline reproduced exactly |
| D Expanded live end-to-end | fixed840 | 801 | 801 | **668** | **551** | 531 | — | frozen selector gets expanded candidates live |
| B Improved search existing grammar | target152 offline on A final tree | 50 | 50 | 14 | 2 | 1 | YES7/NO145 (any tape-pass41) | expression candidates often overfit; 64-candidate tape-pass audit cap for availability |
| C Expanded discovery identical A evidence | target152 offline on A final tree | 122 | 122 | 75 | 52 | 51 | YES78/NO74 (any tape-pass113) | representation adds+61 exact80 over B on same evidence; no new actions |
| D Expanded live (target152 subset) | target152 | **123** | **123** | **102** | **83** | **78** | — | live probing/elimination with new pool adds+27 exact80 over C's offline same-evidence pool selection |
Arm D changed live pool/probe choices (logs/actions/stats stored per row); C vs B isolates representation/search on identical evidence; B vs A isolates forced existing expression search. No expansion displaced a correct candidate in fixed840 (regressions0; exact1000 regressions0). Behavior availability for B/C is bounded by the 64-pass-candidate audit cap and is reported with that limitation.

## 3. Fixed840 primary comparison (paired by world; 95% bootstrap CI 4000 seed3636)
| Metric | A Frozen Phase34 | D Expanded live | Paired D−A |
|---|---:|---:|---|
| Exact80 | 533/840 | **668/840** | +135 gained / 0 lost (net+135; +16.07pp mean, CI[+13.69,+18.57]pp) |
| Exact1000 | 433/840 | **551/840** | +118 gained / 0 lost (net+118; CI[+11.79,+16.43]pp) |
| Correct selected | 418 | 531 | +113 |
| No candidate | 187 | 39 | −148 |
| Answered80 | 104,480 | 128,160 | +23,680 newly answered (0 lost) |
| Wrong80 | 1,745 | 1,741 | newly answered: **23,605 right / 75 wrong = 0.3167% error** |
| Coverage80 | 77.7381% | **95.3571%** | +17.619pp mean, CI[+15.12,+20.24]pp |
| Error among answered | 1.6702% | **1.3585%** | matched-coverage first min lengths:1.6702%→1.5946% (−0.0756pp, CI[−0.1225,−0.0354]) |
| Actions mean/max | 100/100 | 100/100 | all≤100 |
| CPU mean/max/sum | 1.511s/3.17s | 1.726s/5.5s | modest overhead |
| Timeouts/errors | 0/0 | 0/0 | compose/schema truncations none hit |
**No previously successful worlds regressed** at exact80 or exact1000; regression table empty (`displaced_correct=0`). Target152 headline: produced candidate123, answered both full123, exact80 102, exact1000 83, selected-correct78 (A target0); remaining target failures50 (no candidate29: mostly small_fsm26+two_rates; candidate but not exact21). Long-horizon newly recovered target worlds:83/102 exact1000.

## 4. Fresh mixed420, transfer36, and controls
Fresh generated after freeze, canonical family proportions preserved exactly; overlaps replaced from extra seeds (352 skipped overlaps/reservations across seeds); source same Phase28 generators, no new mechanism families.
| Fresh420 | A Frozen Phase34 | D Phase36 | Paired D−A |
|---|---:|---:|---|
| Exact80 | 266 | **334** | +68 gained /0 lost; mean+16.19pp, CI[+12.62,+19.77]pp |
| Exact1000 | 219 | **277** | +58 /0 lost; CI[+10.48,+17.14]pp |
| Correct selected / no cand | 207 / 97 | 262 / 26 | +55 /−71 |
| Answered80 | 51,680 | 63,040 | +11,360 newly answered; 11,287 right/73 wrong=0.6426% |
| Coverage / error | 76.9048% / 0.9462% | **93.8095% / 0.8693%** | coverage +16.90pp CI[+13.33,+20.48]; matched error 0.9462→0.9191 (−0.0271pp, CI[−0.0658,+0.0019]) |
| Actions max / timeouts | 100 / 0 | 100 / 0 | |
Fresh exact/coverage gains exclude0; matched-error/error differences are inconclusive-to-slightly-improved (CI includes0) with point error lower. Fixed-suite gain clearly transferred.
**Transfer challenge36** (parameter ranges/action-role orders outside Phase28 training, same primitives): A exact80 15/36, exact1000 13/36, coverage52.78%, error0.263%; D **33/36 exact80, 32/36 exact1000, coverage100%, error0.156%** (+18 exact80,0 losses, CI[+33.3,+66.7]pp; newly answered2,720 right2,714/wrong6=0.2206%); transfer supported for new parameter/order instances, but this is not a brand-new combined mechanism family. **Late-trigger control** (4 worlds identical early outputs, divergence102): A exact80 0/4, exact1000 0/4, error80 5.94%; D exact80 4/4, exact1000 2/4, error80 0%, showing correct zero predictions through80 on late pair and partial long-horizon recovery—no uncertainty abstention required by this prompt. Observationally indistinguishable/misleading cases covered by late pair and spurious expression candidates (many overfit tapes but fail behavioral audit: B selected-correct1/50 though any tape-pass41). Previous-solved controls: fixed840 533 A-solved worlds, D lost0.

## 5. Decisions
1. **Did discovery improve?** **YES.** On fixed840 D exact80+135 (668 vs533), exact1000+118, coverage+17.62pp, error1.67→1.36%, newly answered error0.32%; target152 exact80 102, candidate123/answered123. Fresh confirms (+68 exact80/+16.9pp coverage,0 losses). Representation expansion beyond improved expression search is supported by target152 C vs B (+61 exact80 on identical evidence); live elimination adds further selection/probe gains (C75→D102).
2. **Should the extension become the research baseline?** **YES** (Phase36 D). It improves fixed and fresh accuracy/coverage/error with no regressions at both horizons, within100 actions, at modest CPU cost; keep Phase34 as conservative reference. Remaining gap: small_fsm26/two_rates4 families and39 empty worlds; next expansion should add a generic learned finite-state table/double-counter composition.
3. **Were 630/840 exact80, ≥85% coverage, and <2% error achieved in the same fixed-suite run?** **YES:** exact80 **668/840**, coverage **95.3571%**, error **1.3585%** in the same D run. Fresh also reaches all three (334/420=79.5% exact not target; coverage93.81%,error0.87%); API coverage/error targets met on both fixed and fresh. Earlier fresh Phase34 result267/420 remains separate; current fresh Phase36 is334/420.
