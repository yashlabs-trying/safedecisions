# Phase 34 Fixed 840-World Qualification

**On the fixed 840 worlds, Phase 34 achieved 533/840 exact80 and 433/840 exact1000, versus Phase 32 B’s 487/840 and 346/840. Coverage moved from 79.4048% to 77.7381%, and error among answered steps moved from 2.0324% to 1.6702%.**

## 1. Validity, manifest, durability and baseline reproduction
Worktree branch `research/phase34-fixed840-qualification` from `f2ff349`; frozen selector `phase34/elimination.py` verified SHA-256 identical to `6f44642` (`selector_matches_6f44642=true`). Manifest check: all840 unique Phase28 fresh+repeat world IDs, IDs and per-world scoring-tape digests match Phase32 raw/final/full840 exactly; manifest hash `1854c5eca17fe29a4af7a82cc157795bea467714166559fc92cd2b9b43b927fd`. Frozen Phase32 B arm reproduced exactly on every world: **487 exact80, 346 exact1000, 106,720 answered80, 2,169 wrong80, 79.4048% coverage, 2.0324% error, 334 correct-selected, 173 no-candidate** — no discrepancy to investigate. Runner stores each `(world_id,arm)` in SQLite WAL/synchronous FULL with one committed transaction per row, bound to manifest/implementation/config hashes; 2520 rows total (1680 primary B32+P34, 840 secondary GATE), all row hashes valid, 0 failures, 0 timeouts, all actions≤100 (mean100). Interrupt/resume test (`resume_test/resume_test.json`): deliberately terminated after4 committed rows on4 worlds, resumed identical command to12 rows; metrics/descriptors/pool+ trace hashes matched uninterrupted4-world run exactly. Primary pair completion validated before scoring (1680/1680); GATE is secondary using the identical P34 trace/pool.

## 2. Primary results (same 840 world IDs; 100 real-action ceiling; two open-loop tapes)
| Arm | Exact80 | Exact1000 | Correct selected | No candidate | Answered80 | Wrong80 | Coverage80 | Error80 among answered | Actions mean/max | CPU mean/max/sum | Timeouts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Frozen Phase32 B | 487 | 346 | 334 | 173 | 106,720 | 2,169 | 79.4048% | 2.0324% | 100/100 | 1.371/3.167/1151.72s | 0 |
| Frozen Phase34 live repeated (ungated) | **533** | **433** | **418** | 187 | 104,480 | 1,745 | 77.7381% | **1.6702%** | 100/100 | 1.734/5.503/1456.69s | 0 |
| Phase34 disagreement gate (secondary) | 493 | 409 | 418 | 187 | 97,474 | 1,244 | 72.5253% | 1.2762% | 100/100 | 1.734/5.503/1456.69s | 0 |
At1000 steps ungated P34: answered1,306,000, wrong21,604 (1.6542% error), exact433; B32 answered1,334,000, wrong30,916 (2.3175% error), exact346; gate answered1,102,232, wrong10,953 (0.9937%), exact409, abstained80 on283 worlds. Coverage loss is because probes can leave a larger no-candidate pool (187 vs173) and shorter supported prefixes; all answered definitions are original (both trajectories must match every step through horizon; coverage answered/(2*h*840)).

## 3. Paired comparison Phase34 vs Phase32 B on identical worlds
- **Exact80: Phase 34 gained 58 worlds that B missed and lost 12 worlds that B solved** (net +46=+5.48% worlds; paired world bootstrap4000 seed3434: mean+0.0548, 95% CI[+0.0357,+0.0738], excludes0).
- **Exact1000: gained 89 worlds that B missed and lost 2 worlds that B solved** (net +87; mean+0.1036, 95% CI[+0.0833,+0.1238]).
- **Matched-coverage error** (predeclared frozen Phase34 rule: first min(len(B32),len(P34),80) answered steps per tape; paired world bootstrap4000 seed3434; positive is worse): matched651 worlds/104,160 steps; B32 wrong2,097=2.0132%, P34 wrong1,710=1.6417%; mean difference **−0.3715pp, 95% CI[−0.5856,−0.1911]** (improved, excludes0).
- **Per-family exact80 (B32→P34, gains/losses):** alternate_bounds 32→48 (16/0; exact1000 4→48); cooldown_latch 47→50 (3/0); delay_window 46→50 (4/0); double 47→49 (2/0); timer 30→40 (11/1); random_ceiling 23→28 (7/2); random_floor 22→27 (5/0); random_pulse 28→29 (2/1); random_window 43→45 (2/0); hysteresis 23→25 (3/1); reflect 25→25 (3/3); conditional_read 9→5 (0/4); affine_mix/two_rates/stack/small_fsm unchanged. Full per-family metrics and paired intervals in `analysis.json`.
- **12 exact80 regressions: first wrong/unanswered step and correct-candidate availability** (from offline audit; pool cap2000 unresolved0):
  - `2520609b53688d553b92` hysteresis: wrong at step63 tape0; correct available=false.
  - `3ae59f32eb13e4f53bde` reflect: wrong step4; available=false.
  - `5015429db9d7405aa02c` random_ceiling: wrong step72; **available=true** (ranking/probe choice still selected wrong).
  - `5f77c0e8f9d3acf84a61` conditional_read: unanswered step1; available=false.
  - `6e28d3b398f1f4043b6e` random_ceiling: wrong step30; **available=true**.
  - `742e40dd0d307586d26e` timer: wrong step13; **available=true**.
  - `79c85c9696295cbefd3c` random_pulse: wrong step5; available=false.
  - `9024c6e1428dd9ac75e7` reflect: wrong step9; available=false.
  - `976edc02aa204643d814`, `ac828c660b0b9cee1d18`, `c4b440916fa6c2947bea` conditional_read: unanswered step1; available=false.
  - `f0ca7b6f631e6c1a49a3` reflect: wrong step14; available=false.
  Thus 9/12 regressions lost the correct candidate entirely (probe elimination/no candidate), 3/12 still had a correct candidate available but final frozen ranking missed it; all 4 conditional_read regressions abstained at rollout step1.

## 4. Decisions
- **Promotion to the fixed research baseline:** **YES, with coverage caveat.** Phase34 earns promotion on fixed840 because it improves exact80 by+46 worlds (533 vs487, paired CI excludes0) and exact1000 by+87 (433 vs346), matched-coverage error improves by0.37pp CI excludes0, error among answered drops2.03→1.67%, and CPU increase (1.37→1.73s/world mean) is modest; the cost is coverage 79.40→77.74% (−1.67pp relative, −2.1% relative) and 12 exact80 regressions (3 with correct candidate available). If coverage non-inferiority is mandatory, keep Phase32 B as conservative baseline; otherwise promote Phase34 and use gate as optional lower-error/secondary policy (coverage72.53%, error1.28%). Earlier **fresh420 result267/420 exact80 remains a separate benchmark** and is not mixed with this fixed840 score.
- **API targets ≥85% coverage and <2% error:** **NO for Phase34 ungated** (coverage77.7381%<85%, error1.6702%<2%), **NO for Phase32 B** (79.4048%<85%, 2.0324%>2%), and **NO for the gate** (72.5253%<85%, error1.2762%<2%). None simultaneously meets both targets.
