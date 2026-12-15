# Root-Cause Analysis

## What the mechanisms actually changed

### 1. Did they discover more accurate rules?

**Partially and budget-dependently; only aggressive falsification (B) is clearly positive.**

- At B=10 overall, B raised held-out accuracy 67.8%→73.6% (+5.8 pp), reduced silent hallucination 32.2%→25.5%, improved OL80 42.7%→56.5%, and found 2 construction successes vs A's 0. Held-out split: accuracy 62.1%→69.4% (+7.3 pp), OL80 28.1%→42.8%, hallucination 37.9%→28.9%.
- At B=25, overall construction success doubled 4→8/24 (holdout 1→2, dev 3→6); held-out accuracy +1.2 pp.
- At B=100, overall held-out accuracy 87.3%→90.9% (+3.6 pp) and OL80 85.9%→89.4% (+3.5 pp), with identical 17/24 construction success; held-out accuracy 84.9%→86.1% (+1.2 pp), OL80 82.2%→84.8%.
- B produced 179 contradiction events across 96 runs, and positive trace `threshold_holdout_budget25` shows boundary falsification correcting a wrong `drop` effect and achieving 100% held-out accuracy with 25 actions.
- But B is not uniformly better: at B=50 overall accuracy fell 92.1%→88.2% due `produce` dev (A 100%→B 15.6%) and `craft` holdout (A 57.5%→B 21.9%); at B=100 `craft` still regressed. C/D were lower than B in accuracy at every budget and had no extra construction-success gains; D lost `grid` at B=100.

### 2. Did they merely reject more incorrect rules?

**No for B — its main gain came from new evidence improving synthesis, not from gating. It rejected very few correct or incorrect final rules.**

- Across all 96 B runs, only 6 action-rule instances ended non-`SURVIVED` (gated off), despite 179 contradictions; in most cases re-synthesis absorbed the counterexample and kept `SURVIVED`. C gated 18 instances, D 17. A gated whole-model unknowns in 6 instances across its 96 runs.
- `correct_rules_incorrectly_rejected = 0` for B/C/D across all 288 runs: every gated action was one whose ungated final rule was not exact on held-out occurrences. No correct rule was gated off under our metric.
- All three mechanisms eliminated baseline's whole-environment refusals (A: 2 all-refusal runs at B=100; B/C/D: 0), so there is no blanket-refusal masquerade. However C/D lowered useful coverage (B=100 overall 96.2%→90.9%) and lowered hidden-case coverage, while success did not improve.
- Rejection-heavy behavior is visible in hidden cases: e.g., hidden delay at B=100 gates `send`/`tick` (C/D 37.5% coverage, 11.7% hallucination vs A 100% coverage, 31.9% hallucination), but accuracy drops to 33.1% from 68.1%; this is coverage-for-hallucination tradeoff, not better construction.

### 3. Did they help discover missing latent state?

**No — they only helped detect that the visible state is insufficient.**

- `hidden_state_discovered = 0` for every configuration and budget; no mechanism adds latent variables, histories, filters or entity abstractions. Hidden construction success is 0 at all budgets/configs.
- Hidden insufficiency detection improved at B=100: overall hidden envs (6 dev+holdout) 6/6 for C and D, 3/6 for B, 2/6 for A; held-out hidden envs 3/3 C/D, 2/3 B, 1/3 A. At B=10 held-out hidden detection was 3/3 for B and C vs 0/3 A.
- Hidden held-out accuracy at B=100: A 54.0% (coverage 66.7%, hallucination 19.1%), B 70.6% (79.2% coverage), C/D 57.9% (59.4% coverage, 2.5% hallucination). B's number comes largely from avoiding A's whole-model refusal on parity, not from hidden state; C/D's low hallucination comes with lower coverage and still 0/3 construction.
- Hidden delay trace shows the limitation: C/D record 9/22 contradictions and gate two actions, yet final rules contain no timer state and held-out accuracy falls from 68.1% to 33.1%.

### 4. Did they improve composition of environmental mechanisms?

**Mixed/negative overall; small low-budget gain, high-budget regression on interacting rules.**

- At B=10, B improved held-out interacting-rules accuracy 49.4%→57.5%, but at B=100 B/C/D were 74.0–74.4% vs A 85.8%, driven by `craft` (A 57.5% vs B/C 21.9%, D 23.1%). All configurations fail `craft` construction.
- B=50/100 interacting success was 2/3 for all configs; no composition gain. Cross-rule dependency/order probes in C/D did not fix `craft`; at B=100 interacting holdout coverage stayed 100% (all rules SURVIVED) while accuracy worsened because the final synthesized rules were wrong and fit observed evidence.
- D's whole-environment stage generated 99 contradiction events (220 total across stages), the most of any config, but produced no construction improvement and lost `grid` due reward expression overfit. Stress testing found contradictions in evidence but the pipeline had no robust model-selection/rollback step to preserve the better previous rule.

### 5. Did they improve long-horizon (open-loop) accuracy?

- B improved strict OL80 at B=10 overall 42.7%→56.5% (holdout 28.1%→42.8%) and at B=100 overall 85.9%→89.4% (holdout 82.2%→84.8%). At B=25 overall OL80 slightly fell 76.4%→74.5% (dev B 89.2% vs A 87.4%, holdout 59.8% vs65.3); at B=50 B was lower (83.4% vs87.1%).
- C/D did not improve OL80 at high budgets: at B=100 overall C/D 84.9% vs A 85.9%, holdout 80.4% vs A 82.2%. At low B=10 C 53.3%/D45.3% vs A42.7%/B56.5%.
- Long-horizon gain therefore tracks B's rule accuracy improvement; it is not caused by more refusal (which would lower OL coverage) and is inconsistent across budgets.

### 6. Did they require excessive real observations?

**No for B; C/D cost more for no success benefit.**

- B used 3,684 discovery actions across 96 runs vs A 4,376, C 4,246, D 4,334. At held-out budget 100 B averaged 82.5 actions/env (A 97.5, C 93.3, D 96.3) with equal success and higher held-out accuracy.
- At budget 10/25 B used the full budget (10.0/23.9) where useful; no configuration exceeded 100 discovery actions/env; evaluation verification was separately fixed at 240 actions/run (92,160 total), same for all.
- CPU: B was cheapest (33.5 s total CPU vs A 57.0, C 50.0, D 64.8); D most expensive. Peak per-run Python allocation ≤2.45 MB. No GPU/LLM/paid API usage.

## Largest measurable benefit and remaining bottleneck

### Largest benefit

**Aggressive rule falsification (B) at sparse observation budgets (10–25 actions)**, plus a data-efficiency benefit at budget 100 (same success with fewer actions). It improves both rule accuracy and long-horizon open-loop accuracy while detecting many real contradictions. Cross-rule interrogation (C) has a narrower diagnostic benefit: hidden-insufficiency detection (6/6 hidden overall at B=100 vs B 3/6; held-out 3/3 vs 2/3) and lower hallucination at lower coverage, but no construction-success gain. Whole-environment testing (D) adds cost and contradictions without improving construction success and can add reward overfitting.

### Remaining bottleneck preventing further progress

The same three Phase 19 bottlenecks remain, now with more evidence:

1. **Missing predictive latent state (dominant for hidden worlds).** No mechanism introduces latent variables; hidden success remains 0 at every budget/config. Cross-rule context probes detect contradictions, but cannot turn detection into a latent state/update representation. Hidden delay/parity traces show detection without discovery.
2. **Non-monotonic rule/reward synthesis under evidence changes + no model-version selection.** More real evidence does not guarantee a better hypothesis: `produce` and `craft` regress when added probes change best-fit expressions, and D's reward formula changes on `grid` with action rules exact. `SURVIVED` certifies fit to finite observed evidence only; no held-out/probe-based version comparison, no reward/termination validation, and no positive-coverage requirement. Gating action rules cannot catch wrong reward expressions or spurious rules that fit all observed (mostly negative) evidence.
3. **Positive-coverage/evidence balance and identifiability.** Falsification targets boundaries and negative/seldom cases, which can starve positive composition evidence (e.g., `craft` `build=false`). A real improvement needs active probe selection that balances counterexamples with positive coverage, plus calibration/UNKNOWN when a component is unidentifiable. Cross-rule/whole-env probes are useful as safety/coverage diagnostics but consume action budget and currently reduce useful coverage.

## Failure causal chain (observed)

`Probe priority skew / added evidence` → `re-synthesis chooses a different spurious rule or reward (and/or unresolved hidden effects)` → `model fits observed evidence (SURVIVED) but fails held-out` → `gating either passes wrong rule (no contradiction observed) or gates whole actions (coverage drops)` → `construction success unchanged or regressed at high budget`. This is upstream of the simulation core, which remains unchanged and exact for faithful specifications (Phase 19 evidence).
