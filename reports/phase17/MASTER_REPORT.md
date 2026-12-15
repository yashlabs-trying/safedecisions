# Phase 17 — Unified World Discovery, Causal Learning and Adversarial Validation

**Branch:** `codex/phase17-unified-world-discovery`  **Baseline:** SafeDecisions commit `1da5337` (Phase 15 production baseline)  **Environment:** Apple M5, 16 GB unified memory, macOS arm64, Python 3.15.0, Rust/cargo 1.100.1, CPU-only, no paid API.  **Core constraints preserved:** production Rust core unchanged; frozen REALITY-QUAL evaluator unchanged; original historical evidence preserved; no upstream implementation copied; no push/publish.

## Executive verdict

**CONDITIONAL GO.** The Phase 17 layer now builds compact executable world models
from raw interaction on all six frozen executable families and solves 11/12 unfamiliar
semantic probes without manually supplied domain rules. It also detects 20/20 hidden
polarity changes, rejects all 15 negative transfer cases, rejects all 78 genuinely
contaminated experience candidates, prevents all 3,000 partial-model false SAFE
queries (returning UNKNOWN instead), and executes 18/18 validated learned models for
10,000-step horizons with zero transition errors (180,000/180,000). It is **not** a
general environmental intelligence: scalability stops near four independent state
variables under the bounded synthesis budget, two frozen-suite random-action cases
still had subtle rule errors, low-budget construction has high silent hallucination
unless the qualification boundary refuses predictions, and transfer evidence exists
only for synthetic activation mechanisms.

## Questions required by the mission

1. **Can we automatically construct unfamiliar environments?** Yes within the six
   frozen families and the supported compact rule families: 118/120
   (98.3%) frozen suite, 11/12
   unfamiliar-semantics probes. Unsupported representations return UNKNOWN
   (4/4).
2. **How much prior knowledge is still manually required?** Zero domain transition
   rules; only the generic interaction interface (raw observation vector, action
   labels, reward/terminated/invariant observations). The generic rule grammar is a
   prior; unsupported mechanisms produce UNKNOWN.
3. **How many observations do we need?** Median construction cost: 399.5
   real actions / 900.0 counted interactions (including reset,
   snapshot, restore and observation calls), median 3.68s per world.
   At a 100-action budget, active discovery reached 98.4% accepted accuracy at 85.3%
   acceptance coverage; 99% with ≥80% coverage was not reached within 100 actions.
4. **Can we discover compact environmental mechanisms?** Yes: inspectable typed AST
   rules compile to existing Graph IR; derived state rules, guards, conditionals,
   arithmetic, thresholds, and dependency propagation are synthesized deterministically.
5. **Can we actively prove existing adapters wrong?** Yes for 30/30 mostly via hybrid
   falsification (100%, 0 false rejections of exact adapters); conformance/random/info-gain
   alone detected 93.3%/93.3%/96.7%. Rare delayed defect was missed at budget 10 and
   detected at 17 probes under budget 100, confirming budget-dependent falsification.
6. **Can we distinguish competing causal explanations?** Bounded competing hypotheses
   retained the true in-grammar hypothesis in 20/20 cases and emitted 100% correct
   counterfactuals when agreed (80.8% coverage), while the single-hypothesis baseline
   made 32/872
   wrong live predictions. Outside-grammar cases eventually produced UNKNOWN in 4/4,
   though all remaining candidates briefly agreed on 4 wrong steps before elimination.
7. **How long can simulation remain faithful?** 18/18 learned models with 100% exact
   transitions through 10,000 steps (180,000 transitions). In a deliberately corrupted
   partial-model scenario the first error remained at step 3; adaptive uncertainty
   refused stale predictions and closed-loop repair restored 97/97 remaining steps.
8. **Raw hallucination rate?** 0% on validated exact learned models across 6,000
   held-out predictions; 8.4% at the
   100-action low-budget boundary when unvalidated raw models are trusted.
9. **Silent hallucination rate?** 0% for validated exact models; at low budget active
   construction 1.6% at 100 actions, 9.1% at 50, 25.3% at 20, 91.7% at 5. Phase 17's
   qualification boundary refuses unvalidated models (UNKNOWN), trading coverage for safety.
10. **How much useful prediction coverage do we retain?** 100% on exact validated models
    (SQLite 98.6% due one retained alternative), 83.6% in the matched 100-action ablation
    with 99.8% accepted accuracy, 85.3% at budget 100 in the learning curve.
11. **Can we detect hidden behavioral changes?** 20/20 hidden actuator polarity changes
    after an observable change, 20/20 injected hidden-mechanism
    variations, 0 false alarms on controls, and 0 stale-rule acceptances after detection.
12. **Can we transfer knowledge safely?** Positive synthetic mechanism transfer: 5/5
    provisional accepts, median 10.5× fewer interactions than scratch construction.
    Negative/misleading transfer: 15/15 rejected; 0 wrong
    transferred predictions admitted as trusted.
13. **Can we correct incorrect models without extensive relearning?** 6/6 drift cases
    detected and repaired; 6/6 repaired models completed held-out trajectories; 6/6
    cases preserved all unaffected rule ids. Average revalidation needed 1–2 rounds.
14. **Can we generate independently qualified RL experiences?** Yes as an interface and
    bounded corpus: 621 admitted across classes (60 observed, 561
    qualified simulated), 90/90 stratified verified
    state/reward/terminal matches, 0 false completions; 3/3 original and 3/3 novel
    reward-hacking candidates rejected; 78/78 contamination candidates rejected.
15. **Are we genuinely computationally cheaper?** Simulation core remains fast (e.g.
    3644367.9937025323 incremental transitions/s on the
    local benchmark). Learned-model end-to-end is not cheaper for small one-off tasks:
    construction cost is hundreds of interactions. Learned FS simulation runs at
    1,016,088 transitions/s via the
    JSON process wrapper vs 1,161,553/s for
    the in-memory Python world; against real OS operations from the frozen baseline
    (≈27 µs/op) the break-even is roughly 33k predictions.
16. **Which mechanisms from the three repositories helped?** AALpy-style active
    membership/counterexample probing and conformance strategy portfolio materially
    improved adapter falsification and hypothesis elimination. WorldCoder/Schema-style
    executable rule representation + prediction/observation mismatch + versioned revision
    materially enabled rule discovery, drift correction and experience invalidation.
    No upstream code was copied.
17. **Which mechanisms should be removed?** Optimistic prediction as fact, unvalidated
    reward editing, full-history prompt replay, generated Python execution, unrestricted
    explicit-state enumeration, and mandatory LLM synthesis. In our own layer, overly
    broad alternatives were costly and were pruned by validation evidence; unbounded
    state novelty exploration wasted budget on uncounted counters and was replaced by
    bounded-value active coverage.
18. **Remaining five biggest scientific weaknesses.** (1) Scalability of deterministic
    synthesis beyond ~4 independent variables; (2) hidden/rare mechanisms can remain
    unobserved until budget allows; (3) no general entity/parameter-parameterized lifting
    of rules across arbitrary structural changes; (4) competing hypotheses can briefly
    agree on wrong outcomes when the true mechanism is outside the library; (5) no
    neural/statistical inductive leap for complex software behavior.
19. **Remaining five biggest engineering weaknesses.** (1) Python synthesis cost per
    model (SQLite ≈19s) and retained alternatives; (2) process-wrapper overhead and lack
    of production timeout/resource caps in the discovery loop; (3) no persistent rule
    database/version store beyond JSON evidence; (4) independent verifier for RL rewards
    is caller-supplied rather than generally synthesizable; (5) duplicate-heavy training
    candidate generation.
20. **Distance from ultimate objective.** Substantial progress on measurement-backed
    closed-loop world construction (from 0/120 automatic frozen construction to 118/120,
    0/12 unfamiliar to 11/12), but still far from general autonomous environmental
    intelligence; treat as a qualified research layer, not a finished system.

## Qualification scorecard (scoped measurements)

| Metric | Previous baseline | Minimum target | Exceptional target | Observed | Verdict |
|---|---:|---:|---:|---:|---|
| Computational correctness | 100% tested, 68/68 tests | No regression | No regression | 68/68 core tests; 120/120 native compile/run | **PASS** |
| Unfamiliar-semantics discovery | 0/12 | 60% | 90% | 11/12 (91.7%) | **PASS** (supported grammar) |
| Automatic frozen-suite construction | 0/120 | 60% | 90% | 118/120 (98.3%) | **PASS** (within 6 executable families) |
| Accepted transition accuracy | Variable | 95% | 99.9% | 100% validated exact; 99.8% at 100-action qualified ablation | **PASS** scoped |
| Acceptance coverage | Unqualified | 80% | 95% | 100% validated exact; 83.6% 100-action qualified; 85.3% budget-100 curve | **PASS/PARTIAL** |
| Invalid adapter detection | Weak | 95% | 99% | 30/30 hybrid; 29/30 info-gain; 28/30 random/conformance | **PASS** scoped (hybrid); PARTIAL others |
| Hidden polarity after observable change | 0/20 | 19/20 | 20/20 | 20/20 | **PASS** |
| Observation efficiency vs random | Unqualified | 3× | 10× | budget-100 accuracy 98.4% vs 88.7%; transfer reduction 10.5×; construction still ~400 actions | **PARTIAL** |
| Transfer observation reduction | Unqualified | 2× | 5× | 10.5× median (synthetic mechanism transfer) | **PASS** scoped |
| Silent hallucinations | 99.85% stress case | <1% | <0.1% | 0% validated exact; 1.6% tool/software 100-action; 0/3000 false SAFE boundary | **PASS/MIXED** by budget |
| False SAFE on partial models | 3000/3000 | <1% | Zero observed | 0/3000 new boundary | **PASS** (returns UNKNOWN) |
| Hallucination detection recall | 0% stress case | 95% | 99% | 20/20 hidden variants (100%); partial-model boundary detects by refusal | **PASS** scoped |
| Median first-error horizon | 3 steps | 1,000 | 10,000 | no error through 10,000 for 18/18 learned models | **PASS** scoped |
| Complete 100-step fidelity | Unqualified | 98% | 99.9% | 18/18 × 10,000-step exact; 118/120 frozen cases in held-out valid+random | **PASS/PARTIAL** |
| Complete 1,000-step fidelity | Unqualified | 95% | 99% | 18/18 (100%) | **PASS** |
| Complete 10,000-step fidelity | Unqualified | 90% | 99% | 18/18 (100%) | **PASS** |
| Reward-hacking rejection | 0/3 | 100% original | 100% novel | 3/3 original, 3/3 novel | **PASS** scoped |
| Core throughput regression | Baseline | <5% | None | core untouched; 68/68; local incremental 3,644,368 t/s | **PASS** |
| End-to-end cost reduction | Unestablished | 3× | 10× | not achieved for small tasks; break-even ≈33k predictions vs real OS ops | **FAIL/PARTIAL** |

## Subjective ratings (out of 10, evidence-qualified)

- Simulation core: **9** — unchanged, fast, exact on 180,000 learned-model transitions and 68 core tests.
- World construction: **8** — 118/120 frozen, 11/12 unfamiliar, 0 manual domain rules; 2 subtle random-action failures.
- Rule discovery: **8** — compact executable rules compiled to Graph IR; still deterministic grammar bound.
- Data efficiency: **6** — active beats random and reaches 95% by 100 actions, but construction typically needs ~400 actions and 99% threshold needs more.
- Knowledge transfer: **7** — 10.5× reduction and 15/15 negative rejection on synthetic activation mechanisms; frozen cross-family transfer not qualified.
- Long-horizon fidelity: **9** — 18/18 complete at 10,000 steps; requires validated model or correction loop.
- Hallucination prevention: **8** — zero silent hallucination on validated models and 0/3000 false SAFE; low-budget unvalidated policy still hallucinates unless gated.
- Computational efficiency: **6** — core excellent; construction dominates one-off economics; process wrapper/parallelism not optimized.
- RL readiness: **7** — admission/quarantine/invalidation and reward-hacking defence work; corpus is synthetic/bounded and caller must supply independent verifier.

## Per-capability verdicts

- Core simulation: **GO** (unchanged, regression-free).
- Automatic world construction: **CONDITIONAL GO** (six families/supported grammar; returns UNKNOWN on unsupported; scaling boundary ~4 independent variables).
- Adapter falsification: **GO** within tested budgets; counterexamples scoped, not proofs.
- Competing hypothesis engine: **CONDITIONAL GO** (bounded, useful, coverage tradeoff; outside-grammar overconfidence briefly occurs).
- Uncertainty-aware simulation: **GO with scope caveat** (prevents false SAFE; acceptance coverage depends on validation/alternatives).
- Knowledge transfer: **CONDITIONAL GO** (synthetic mechanism transfer only).
- Drift detection/correction: **GO** (20/20 polarity, 6/6 repair; requires informative observations).
- RL experience admission: **CONDITIONAL GO** (no neural training; independent reward/terminal verifier required).
- Scalability: **NO GO** beyond bounded compact scope (explicit state fails at ≥4 vars under caps; compact terminated at 8 vars/15s).
- Overall Phase 17: **CONDITIONAL GO** for controlled research integration; **NO GO** for unrestricted production autonomy.

Raw evidence: `reports/phase17/raw/*.json`; artifacts: `reports/phase17/evidence/*.json`.
