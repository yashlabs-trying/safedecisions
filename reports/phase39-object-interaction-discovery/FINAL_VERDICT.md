# Phase 39 — Object-interaction discovery: sealed verdict

| Architecture | Paired intervention success | False causal claims | Exact80 | Coverage | Cost per world | Adopt / adapt / reject |
|---|---:|---:|---:|---:|---|---|
| Current grid learner (Phase37 baseline) | 0/44 (0.00%) | 0 | 0/44 (0.00%) | 0.0000 | 12 actions; 0.0046 s CPU | **Reject** — cannot represent object rules; zero surviving hypotheses |
| AutumnSynth-style local synthesis (A) | 20/44 (45.45%) | 0 | 20/44 (45.45%) | 0.6693 | 12 actions; 0.0088 s CPU | **Reject as primary / retain** simple selective/push/click rule fit; fixed evidence leaves delay/timer/update-order/composition ambiguous |
| Relational object-oriented dynamics (B) | 42/44 (95.45%) | 2 | 42/44 (95.45%) | 0.9545 | 17.50 actions; 0.0182 s CPU; 11.0 actions per probe | **Adapt** — highest headline success, but two deterministic overclaims on stochastic controls and costlier probes |
| COInS-style interaction chains (C) | 41/44 (93.18%) | 1 | 41/44 (93.18%) | 0.9318 | 16.07 actions; 0.0158 s CPU; 8.14 actions per probe | **Adopt as primary** — ties B on every deterministic/timer/switch/transfer world, fewer stochastic overclaims, cheaper probes |
| Frozen hybrid (relational fit + C timing probes) | 41/44 (93.18%) | 1 | 41/44 (93.18%) | 0.9318 | 16.07 actions; 0.0159 s CPU | **Reject as a separate addition** — bit-for-bit identical outcomes to C; no measured hybrid gain |

*Sealed run:* 44 worlds (10 fixtures × 4 seeds + 4 extra held-out composition worlds), frozen commit `154b145`, evaluated once after freeze with no learner changes. “False causal claims” is the frozen raw metric: on `timer` it flags deterministic switch claims (truth is an unconditional timer); on `stochastic` it flags deterministic switch-delay claims even though latency has a hidden random component. On the timer/disconnected-switch controls specifically, **all learned arms made 0 false claims**; the counted claims above are stochastic deterministic overclaims. B/C/Hybrid achieved timing-exact, paired-exact success on **40/40 non-stochastic worlds**, including **8/8 held-out composition** worlds. All reported false-changed-cell counts and emitted error were 0; no timeouts or candidate truncations occurred (candidate cap 10, max survivors 10). Peak memory was 26.41 MB RSS for the dev process (per-arm RSS was not instrumented separately; dev wall time 1.67 s).

## Recommendation
Adopt **C: COInS-style causal/timing probing over a shared executable relational rule fitter** as the Phase39 primary. On the sealed suite it matches B and Hybrid on every deterministic, timer, connected-switch, update-order, and composition-transfer world (40/40), produces the same 100% held-out composition transfer as B, uses ~1.4 fewer actions per world overall (probe 8.14 vs B's 11.0 actions), and makes fewer stochastic deterministic overclaims than B (1 vs 2). The C timing/contact-varied probe component is the measured improvement over A's fixed evidence; the common executable rule fitter is what enables push/switch/click composition.

B has the highest raw paired score only because it wins one additional stochastic world (`stochastic_9900`, 42 vs 41/44; paired difference C−B = −2.27 pp, 95% world-bootstrap CI [−9.09, 0.00] pp), but that success is accompanied by a false deterministic-delay claim on a hidden-stochastic machine. No arm handles stochastic latency safely: A abstains (0 claims, 0 paired), B claims on 2/4, C/Hybrid on 1/4, and the remaining stochastic worlds abstain with zero survivors. Do **not** adopt B over C on the strength of one stochastic chance event.

C and Hybrid are indistinguishable here (paired difference 0.00 pp, CI [0.00, 0.00]; identical rows). The hybrid adds no sealed benefit over its C component, so keep C as the minimal primary. Causal attribution between B's “relational representation” and C's “interaction-chain” selection is limited by our local implementation: both share one rule grammar and fitter; the measured difference is the probe policy, not a separately isolated representation.

## Sealed results (end-to-end, 44 worlds)
- **Baseline:** 0/44 paired and exact80; 0 coverage; no surviving candidates.
- **A (no active probes):** 20/44 paired; solves the 20 simple selective/same-color/push/click worlds, fails all 4 switch-delay, 4 timer, 4 update-order, 8 composition, and 4 stochastic worlds. Identical fixed-evidence run also 20/44 (coverage 0.6693, timing 18/44 unique).
- **B:** 42/44 paired/exact80 (95.45%), coverage 0.9545, timing 22/44 (20 deterministic + 2 stochastic chance), probe on 22 worlds, first-correct mean 17.76 actions; stochastic 2/4 paired with 2 overclaims.
- **C:** 41/44 paired/exact80 (93.18%), coverage 0.9318, timing 21/44, probe on 22 worlds, first-correct mean 16.17 actions; stochastic 1/4 paired with 1 overclaim.
- **Hybrid:** identical to C (41/44, 1 overclaim, same actions/probes/cost).
- **Identical-evidence mode:** baseline 0/44; all four learned arms 20/44 (45.45%), coverage 0.6693, timing 18/44, 0 overclaims, no active probes. Thus active probe selection, not different static fitting, drives the sealed gain in this implementation. The delayed worlds leave 8 surviving switch/timer/update-order modes and abstain.
- **Transfer:** held-out composition (new seeds/colors/layout) 8/8 paired, 100% coverage, 1 probe each, 20 actions C vs 23 B; A 0/8 paired (coverage 0.5117, timing correct 8/8 but not unique); baseline 0/8.
- **Paired comparisons (end-to-end, 10k world bootstrap):** C−A +21 gains/0 losses, +47.73 pp, CI [31.82, 63.64]; B−A +22/0, +50.00 pp, CI [34.09, 65.91]; C−B 0 gains/1 loss, −2.27 pp, CI [−9.09, 0.00]; Hybrid−C 0/0, CI [0, 0].
- **Ablation (remove C timing probes, use B generic greedy probe policy):** deterministic/transfer rows unchanged at 40/40; probe cost rises 8.14→11.0 actions and overall actions 16.07→17.50; stochastic paired 1→2 but deterministic overclaims 1→2. So the timing-probe component saves probe cost and slightly reduces stochastic overclaim, but does not improve deterministic success beyond the shared fitter; the stability advantage is not a large accuracy claim.
- **Diagnostics:** false-changed cells 0/0 all arms; emitted error 0/0; no truncation/timeouts; mean candidates C 51.82, B/A 75.82, baseline 256; perfect-tracker diagnostic gives delta 0 because the public grid directly exposes objects and same-color identity is resolved from evidence. This suite does not exercise touching/occlusion identity ambiguity, so the tracker result is **not evidence** about an occluded-perception regime.
- **Frozen source/license status:** local paper-faithful reimplementations; upstream Julia not run (`julia_not_installed`); both upstream repos report no declared license at pinned commits; no upstream code copied. See `SOURCE_INVENTORY.md`.

## Failure classes
1. **Static ambiguity / no active probe (A):** switch-triggered delayed door and unconditional timed door (and update-order variants) explain the same fixed exploration trace; A keeps 8 survivors and returns UNKNOWN rather than committing.
2. **Hidden stochastic latency (B/C/Hybrid):** the world has switch activation with random extra delay; arms have no stochastic-latency hypothesis. When observations happen to fit a point-delay rule they emit it (overclaim) and may match a paired rollout by luck; when evidence conflicts they keep zero survivors and abstain. Neither behavior is calibrated uncertainty.
3. **No object-rule representation (baseline):** Phase37 candidates all eliminated; 0 coverage.
4. **Untested perception risk:** ambiguous touching/occluded same-color objects and layout changes beyond the generated fixtures are not present; no claim is made there.

## Representative replayable traces
Raw rows: `raw/sealed/sealed.json`; selected compact rows: `traces.json`. Replay by reconstructing `phase39.toy.generate(fixture, 1, seed_offset=seed)[0]` and calling `run_arm(arm, world=..., mode='end2end')`.
- `C_coins/timer_9500`: 2→4 survivors after an 8-action `delayed_push` probe; 20 actions; paired success, timing tick 5→5; truth timer tick 5. `A_autumnsynth/timer_9500`: no probe, 8 survivors, UNKNOWN, 12 actions (failure witness).
- `C_coins/composition_9800`: 8-action delayed-push probe; 20 actions; door delay 2/tick3 predicted exactly; 8/8 composition transfer. `A_autumnsynth/composition_9800`: 8 survivors, no unique prediction despite correct timing.
- `C_coins/stochastic_9902`: 4 deterministic switch-delay survivors, paired success by chance with false overclaim; `B_relational/stochastic_9900`: same overclaim class with delay1 predicted; `C_coins/stochastic_9901`: 0 survivors, abstention.
- Note: frozen code records `trace_hash=None` for end2end rows (only identical mode assigned it); replay is deterministic by fixture seed/arm/mode and raw rows carry survivors, probe kinds, action counts, metrics, and CPU.

## Limitations and smallest resolving experiments
- Local implementations share a common rule grammar/fitter and differ mainly in probe policy; this is not a clean test of three independent representation classes. Next: separate representation-only fits on frozen identical data, and add a no-probe B vs C decomposition.
- Stochastic worlds need an explicit latent-delay/noise hypothesis and calibrated abstention; current metric conflates an occasional matching rollout with causal correctness. Next: increase stochastic seeds and score overclaim separately from coverage.
- Add touching/occluded same-color and multi-object interaction-chain fixtures to test tracker diagnostics; add larger action budgets/snapshot analysis at 25/50/100 actions (current active arms resolve delay worlds in one ~8–11-action probe and total 16–23 actions, so 25/50/100 snapshots are all already-resolved states; raw rows only record final and first-correct action).
- Upstream Julia arms were not runnable; license status unresolved at pinned commits.

## Reproduction
```bash
cd /Users/harshvardhansinghshekhawat/phase39-object-verifier
PYTHONPATH=. /Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python phase39/experiment.py --split dev --out reports/phase39-object-interaction-discovery/raw/dev
PYTHONPATH=. /Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python phase39/experiment.py --split sealed --out reports/phase39-object-interaction-discovery/raw/sealed
PYTHONPATH=. /Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python phase37/test_phase37.py
PYTHONPATH=. /Users/harshvardhansinghshekhawat/spatial-ir-research/.venv/bin/python phase38/test_phase38.py
```
Frozen learner hashes, split seeds, raw SHA-256s, and post-freeze analysis note are in `freeze.json`; pair counts and bootstrap details are in `analysis.json`.

## Plain-language action → object → condition → delay examples / first failed links
- **Baseline (grid learner):** seeing a player touch a crate never becomes a persistent object rule, so the first failed link is **move/push → crate → nothing learned** (0/44).
- **A (AutumnSynth-style):** pushing a crate onto a switch vs waiting through the same number of ticks both leave the door opening as “switch delay ~4” **or** “clock tick 5”; the first failed link is **why did the door open → connected switch vs independent clock → ambiguous (UNKNOWN)**.
- **B (relational):** pushing the crate onto the switch is linked to the door with a fixed delay (e.g. delay 1), but on a stochastic world the true delay is **1 or 2 at random**; the first failed link is **switch → door → deterministic delay claimed → stochastic latency ignored**.
- **C (COInS-style, recommended):** push right moves the crate onto the switch and the door turns open at tick 5 in both contact and no-contact probes; the rule is **any action? → door → no contact needed → opens at fixed clock tick 5** (for composition, **push crate onto switch → door → after exactly 2 ticks**; **click lamp → lamp → toggles off/on**). Its first failed link is the same stochastic one: a chance-fit delay is claimed deterministically instead of carrying a stochastic-latency/noise alternative.
- **Hybrid:** same first failed link as C on stochastic latency; on deterministic timer/composition worlds it reproduces C's **push crate → switch → door after 2 ticks** and **click lamp → off→on** chains exactly.
