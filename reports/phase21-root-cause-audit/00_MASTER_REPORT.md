# Phase 21-Q — Independent Discovery and Reliability Root-Cause Audit

**Branch:** `research/phase21-independent-root-cause-audit` (worktree `/Users/harshvardhansinghshekhawat/phase21-audit`)  
**Audit start:** Phase21 results commit `c6f9693`; Phase21 frozen implementation `75b0fa4`; sealed-benchmark freeze commit `1ca6ef1`.  
**Constraints:** production `phase17/` and Rust core untouched; historical Phase21 evidence untouched; no runtime LLM calls, no paid inference, no GPU; CPU-first; local commits only, not pushed.

## 1. Independent verification of Phase 21 claims

Recomputed directly from `reports/phase21-latent-discovery/raw/phase21_results.json` (1,260 records = 36 envs × 5 configs × 7 budgets) and checked Phase21 freeze hashes (all match). Verified:

| Claim | Verified value | Denominator note |
|---|---:|---|
| Deterministic hidden discovery, E budget 500 | **20/27 (74.1%)** | 27 deterministic hidden envs (30 hidden incl. 3 ambiguous) |
| Held-out hidden discovery, E budget 500 | **10/14 (71.4%)** | deterministic hidden holdout; 14 of 15 hidden holdout excl. stochastic |
| Deterministic hidden discovery, D budget 500 | **18/27 (66.7%)** | held-out 9/14 |
| Strict 1000-step success, E / D budget 500 | **13/27 / 12/27** | intersection with genuine80; held-out 7/14, 6/14 |
| Construction success (strict 80), E / baseline budget 500 | **25/36 / 6/36** | all envs; A/B 6/36, C 5/36 |
| Held-out 1000-step transition accuracy, E / A budget 500 | **81.35% / 54.68%** | strict open-loop, no resync |
| Silent hallucination, E / A budget 500 | **12.88% / 36.50%** | wrong emitted / emitted; E 4,328/33,614 |
| False SAFE, E / A budget 500 | **3,158 / 7,477** | accepted wrong / accepted emitted; E 3,158/26,091=12.10% |
| Unnecessary latent invention on negative controls | **0/42** | all budgets, D and E |
| Correct whole-model refusal on ambiguous cases | **0/21** | D/E; A 14/21, B 16/21 |
| KeyError failures / computational timeouts | **24 / 10** | 34 error records total; 12+12 KeyError, 6+4 timeouts D/E |
| Successful discovery median hypothesis checks | **409–615** | includes cheap logical-consistency checks; max 2,043 |
| Targeted experiments / construction revisions | **3–6 / 6–8** | medians for successful runs |
| Real actions at validation | **18–70** | medians by budget; no discovery at 5–10; max 442 |

**Denominator corrections/clarifications:** Phase21's `hidden_n=30` in its aggregate summaries includes the 3 ambiguous stochastic envs; genuine deterministic hidden discovery is properly out of **27** (and held-out out of **14**, not 15). Counts of "correct whole-model refusal" are out of 21 ambiguous runs (3 envs × 7 budgets). The 34 errors include both KeyErrors and timeouts; 10 runs also have `timed_out=true`.

## 2. Independent sealed benchmark: the biggest finding

A **32-environment sealed benchmark** (16 dev / 16 held-out; 23 true hidden-state mechanisms, 4 familiar-with-unfamiliar-parameters controls, 1 observable rare-exception, 2 stochastic ambiguous, 2 negative controls) was implemented independently, frozen (`1ca6ef1`), and run with the frozen Phase21 implementation. Full results in `17_FRESH_SEALED_BENCHMARK.md` and `raw/sealed_results.json`.

- **Generalization gap:** frozen Phase21 E at budget 500 achieved only **9/23 (39.1%) true hidden-state discoveries overall** and **3/12 (25.0%) on fresh held-out hidden environments**, versus 20/27 (74.1%) and 10/14 (71.4%) on the original benchmark. Strict 1000-step genuine success: **6/23 (26.1%)**, held-out **2/12 (16.7%)**.
- Construction success on the sealed set: **14/32 (43.8%)** overall, **4/16 (25.0%)** held-out (vs 69.4% / 72.2% original). Coverage 88.7%, accuracy 73.5%, hallucination 17.2%, false-SAFE 16.0% of accepted predictions.
- Failures include the known KeyError/timeout defects, hidden counters not recognized, delay4/mod6 outside the hypothesis library, interacting/novel compositions, and wrong proxies; 4 familiar-parameter controls succeeded 3/4 and showed no latent invention; observable negative controls had 0/2 latent inventions; stochastic correct refusal 0/2.
- **Conclusion:** the Phase21 74.1% headline is inflated by benchmark-specific fit to the compact original mechanism library/parameters; genuine generalization is currently roughly **25–40%** for hidden mechanisms. The 80% construction / 90% hidden-discovery release targets are far away.

## 3. What actually worked and why

1. **Contradiction-driven latent generation (D/E) is real.** Config C (incremental partial construction without latent generation) produced **0/189** genuine hidden discoveries across budgets; adding the compact latent library and same-context contradiction trigger raised E to **64/189** across all budgets and 20/27 at budget 500.
2. **Fast template/consistency filtering makes the search tractable.** Of ~408–864 candidates per run, most are rejected in microseconds by replaying candidate updates along real history nodes and checking augmented-state consistency; only the simplest four consistent candidates are model-fitted. The 1,260-run benchmark completed in 211.5 s (CPU only).
3. **Small compact hidden mechanisms are discoverable:** boolean flags, delayed timers, capped counters, previous-action flags, finite modes/modular counters, flag+counter interactions (original benchmark). Several are genuinely learned (not merely detected) and predict unseen 1000-step trajectories.
4. **Aggressive boundary/experiment pressure plus multi-sequence validation helped.** B/A/C baselines cannot represent hidden state; D/E produce much lower hallucination and higher coverage/accuracy. No latent variables were invented on observable controls.

## 4. Why improvements stop at their current level

The dominant remaining failure is **not** candidate-family generation or the Rust execution core. It is **validation/selection/experiment design**:

- **Validated wrong proxies / short-horizon equivalence.** 7 of the 20 E budget-500 genuine discoveries fail 1000-step strict rollout. Their shortest distinguishing sequences are **length 6–8**, while the frozen Phase21 generic probe cache and validation suite are capped at **length 4** (`_probe_sequences(max_len=4)`), and De Bruijn exploration covers 4-action windows. The system therefore cannot generate the smallest counterexample during discovery. Examples: `flag_dev_gate` (correct latent update but press precondition omits `v0 < 5`; shortest sequence `pulse, press×6`, length 7), `mode_dev_gate` (counter proxy instead of 3-mode cycle; 7×`turn` then `act`, length 8), `delay_dev_double`/`delay_ho_burst` (timer correct; value effect overfit after one burst; length 8), `mod_ho_accum5` (counter proxy vs mod5; length 6).
- **The validation suite certifies local equivalence.** `_validate_candidate` executes at most three short fresh sequences (`raw` generic cache) and refits candidates; it never requires uniqueness/behavioral-equivalence class or long-horizon disagreement. Wrong latent representations can pass (e.g., `mode_ho_accum` selected `counter_inc_reset` instead of mode3; `mode_ho_gate4` selected an unbounded counter proxy whose shortest distinction is length 11, and it still passed the original 1000-step evaluation schedule due action-order aliasing).
- **Observable-rule synthesis also overfits boundaries** even under a correct latent hypothesis: `flag_dev_gate`/`prev_ho_pair` are correct latent families but learned press/use effects are decision-tree overfits of observed values, failing at larger counters (shortest 6–7).
- **Same-observed-context trigger misses monotonic hidden counters.** `cnt_dev_bonus` and `cnt_ho_phase` never set `need_state_recognized_action` (0/500 actions) because continuous De Bruijn exploration never revisits a visible state value with a different hidden state; informative root-branch experiments make need-state recognized (at action 10/6) but effect synthesis/validation still fails. Both remain undiscovered even with oracle correct hypothesis supplied (Experiment B), because hypothesis generation is never invoked without need-state recognition (in frozen B/C) or observable effect fitting fails.
- **Hidden ground-truth state supplied is not sufficient for three mechanisms.** Experiment A (full state exposed, budget 500 E): construction success 24/27, 1000-step complete 19/27; `cnt_bonus`, `cnt_phase`, `mode_router` still fail. Oracle correct hypothesis supplied (B): also 24/27 and 19/27. Expanded effect-synthesis grammar (max_depth6/more candidates) fixes `mode_router` (oracle B becomes 25/27, 20/27) but not `cnt_bonus`/`cnt_phase`. Thus remaining errors are a mix of **observable effect-rule synthesis/generalization** and **hypothesis trigger/validation**, not execution or latent representation per se.
- **Implementation defects:** 24 KeyErrors from stale cached latent node maps for deferred consistent candidates (`phase21/engine.py:898-907`, `1150`, `1168`; `latent` computed at generation time is indexed with new node IDs after later evidence). 10 computational timeouts at the 2.5 s per-run cap. A diagnostic subclass that recomputes latent maps and allows 8 s raises completed E/D genuine80 from 20/18 to **22/27** and strict1000 from 13/12 to **15/27** (still with 2 timeouts: `cnt_ho_balance`, `mode_dev_router`). Increasing time to 30 s recovers `prev_dev_repeat` (D) and `prev_ho_pair` (D 80-step, not 1000) but not balance/mode_router; these are not solely compute-bound.
- **Stochastic/ambiguity:** D/E never achieve whole-model refusal on ambiguous envs (0/21) and emit accepted predictions with false-SAFE (2,137 all budgets; 104 at E budget 500), because the visible partial model remains gated by `SURVIVED` action fits to finite evidence; there is no stochasticity/identifiability gate and no uncertainty representation.
- **Self-attested validation certificate:** `validated_latent_discovery` is an internal boolean, gate statuses are a mutable map, rule IDs/validation scope are not content-bound or rechecked on mutation; a model can self-certify. All 111 false-SAFE predictions in validated-latent models (E budget 500) overlap this defect.

## 5. Hallucination / false-SAFE root causes (E budget 500, 3,158 false-SAFE)

| Primary cause | False-SAFE count | % |
|---|---:|---:|
| Missing latent state / wrong visible model | 2,939 | 93.07% |
| Environment outside deterministic scope (stochastic) | 104 | 3.29% |
| Incorrect latent proxy (wrong family) | 56 | 1.77% |
| Observed rule synthesis/boundary overfit under correct latent family | 55 | 1.74% |
| Wrong observable rule on control | 4 | 0.13% |
| Numerical/execution error | 0 | 0% |

Overlap: 111 false-SAFE predictions occur in models with a `validated_latent_discovery=true` flag (certificate/validation failure); 4,328 total wrong emitted predictions (all hallucination) include these. Denoms: E budget 500 33,614 emitted / 36,000 steps; 26,091 accepted emitted; accepted accuracy 87.90%; false-SAFE rate 12.10% of accepted. A simple non-validated-hidden abstention monitor (diagnostic) reduces false-SAFE 3,158→115 and hallucination 12.9%→0.46%, but coverage falls 93.4%→75.0% and accuracy 81.35%→74.65% (matched/rows; precision among emitted 99.54%); it would require careful calibration to avoid blanket-refusal scoring.

## 6. Controlled diagnostic summary (oracle assistance, not automatic discovery)

| Intervention | Result | Interpretation |
|---|---|---|
| A. Expose full latent/observable state (no update rule supplied) | E budget 500: 24/27 strict80, 19/27 strict1000 | State representation helps, but 3 mechanisms still fail on observable rule synthesis/grammar |
| B. Supply correct update hypothesis + initial | 24/27 strict80, 19/27 strict1000 | Initialization/composition mostly works; same 3 failures |
| C. Correct candidate among 12 decoys | 24/27, 19/27 | Legitimate experiments identify correct candidate for most; no improvement over B; selected wrong proxies still fail long horizon |
| D. Informative root observations | `cnt_bonus` need-state triggered at10 but not discovered (timeout/validation); `cnt_phase` need-state at6, selected wrong init, h80 3.75% | Information helps recognition, not sufficient; effect synthesis/validation still fails |
| E. Expanded grammar (deeper tree/more candidates) with oracle hypothesis | 25/27 strict80, 20/27 strict1000 | Fixes `mode_router`; counters still fail; grammar expansion partial |
| F. Increased computation + fixed KeyError wrapper | E/D genuine80 22/27 each, strict1000 15/27 each (with 2 timeouts at 8 s); 30 s retries recover 2 previous-action D cases, not balance/mode_router | Crashes/timeouts explain part (4–6 cases), not the main validation bottleneck |
| G. Exact full-state model | 27/27 deterministic hidden 1000/1000 exact by full-state transition; Rust core unchanged; Phase19 GraphIR 8/8×1000 and 68/68 rust tests retained | Execution core is sound; long-horizon gap is model construction, not runtime |
| Fresh sealed benchmark | 9/23 true hidden (39.1%); held-out 3/12 (25.0%); construction14/32 (43.8%) | Reported 74.1% does not generalize to unseen mechanisms |

## 7. API V1 scorecard (strict; no denominator changes)

| Metric | Target | Phase21 E original (B=500) | E original conditional on constructed | Sealed E (B=500) | Verdict |
|---|---:|---:|---:|---:|---|
| Automatic unfamiliar construction | 80%+ | 25/36 = 69.4% (holdout 13/18=72.2%) | — | 14/32 = 43.8% (holdout 4/16=25%) | **Fail** |
| Hidden-state discovery in declared scope | 90%+ | 20/27 = 74.1% (holdout 10/14=71.4%) | — | 9/23 = 39.1% (holdout 3/12=25%) | **Fail** |
| Strict open-loop 80 consecutive steps | measured | 25/36 complete (69.4%) | 100% (trivial by definition) | 14/32 (43.8%) | **Fail** |
| Complete 80-step trajectory accuracy | 95%+ | 25/36 = 69.4% | 100% | 14/32 = 43.8% | **Fail** overall |
| Individual transition accuracy | 99.95%+ | 81.35% all (first80 81.35%) | 99.672% | 73.47% (first80 75.86%) | **Fail** |
| Silent hallucinations | <0.1% | 12.88% | 0.328% | 17.19% | **Fail** |
| Useful prediction coverage | 90%+ | 93.37% | — | 88.72% | Pass original / Fail sealed |
| Runtime LLM calls | 0 | 0 | — | 0 | **Pass** |
| Invalid adapter detection | 95%+ | not implemented/measured in Phase21 | — | not measured | **Unmet/unknown** |
| End-to-end computational savings | ≥3× | E slower than A/B (73.7 s vs 39.8/20.7 s total CPU) | — | E CPU 366 s (timeout-laden) | **Fail** |
| Automatic knowledge accumulation | demonstrated | not present (no persistent memory) | — | none | **Fail** |
| Unhandled crashes within qualified scope | 0 | 24 KeyError +10 timeout | — | 6 KeyError + timeouts | **Fail** |

Statistical caveat: n=36/32 is too small to establish rare-event targets (0.1% silent hallucination or zero crashes). Wilson 95% CI for E budget-500 hidden discovery original 55.3–86.8%; sealed 22.2–59.2%. The observed rates alone violate targets, and sample sizes cannot certify 0.1% bounds.

## 8. Highest-impact narrow research problem

**Automatically generate and select low-cost distinguishing experiments between compact latent-dynamics hypotheses that are observationally equivalent over short histories but diverge over longer/cumulative or boundary-reaching behavior, and require a uniqueness/equivalence-class validation certificate before accepting a model.**

This is not a generic "improve validation" recommendation. Concretely, for a hypothesis set `{H_i}` (including behaviorally equivalent variants), find a minimum-length (or minimum-real-action) sequence `σ` from the current state distribution such that predicted observable outcomes differ on `σ`, with priority for sequences that exceed current short-horizon probes (length/cumulative/boundary), extend the candidate probe generator adaptively beyond 4 actions (or reason symbolically about latent state differences), and accept a hypothesis only if it is the unique member of its behavioral-equivalence class on an independently executed validation suite, or otherwise return UNKNOWN. Diagnostic evidence: every wrong proxy in the original benchmark has a shortest distinguishing sequence of **6–8 actions**, all outside the frozen length-4 probe cache; oracle candidate insertion (C) still fails on boundary effects; fixing validation/experiments and crashes is the largest lever toward 90% hidden discovery and 1000-step persistence. Further details and the 12-point formulation are in `20_NARROWEST_RESEARCH_PROBLEM.md`.

## 9. Deliverables map

`01_ARCHITECTURE_AND_ALGORITHMS.md` … `23_FINAL_VERDICT.md` contain the component audit, successful/failed traces, representation vs discoverability, wrong proxies, long-horizon decomposition, hallucination/verification/uncertainty, consistency-engine requirements, efficiency, crash audit, controlled interventions, sealed benchmark, causal hierarchy, bottleneck ranking, narrowest problem, API gaps, next experiment, and executive answers. Raw evidence/attempts/traces/diagnostics are under `raw/`, `traces/`, `evidence/`, `diagnostics/`. No production changes; commits local only; **not pushed**.
