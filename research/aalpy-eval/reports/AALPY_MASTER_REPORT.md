# AALpy Independent Evaluation — Master Report

**Phase:** 16-C — AALpy Independent Research, Automatic Rule Discovery and Adversarial Qualification  
**Branch/worktree:** `research/aalpy-independent-evaluation` at `/Users/harshvardhansinghshekhawat/aalpy-research-20261214/safedecisions-aalpy-eval`, based on SafeDecisions commit `1da5337`. Main (`a90c012`), Phase 15 branch/worktree, existing uncommitted changes, and frozen REALITY-QUAL datasets were preserved; no push/publish.  
**Upstream:** `DES-Lab/AALpy`, commit `f4cf6d61968f9d04f6b5a1007480b4b1c6fce44b` (`v.2.0.0-6-gf4cf6d6`), pyproject version `2.0.0`, MIT license. Installed editable in isolated Python 3.12 venv on Apple Silicon; CPU-first; no GPU, paid API, or LLM dependency. Upstream tests: `1456 passed, 15557 skipped, 1 xfailed, 81 subtests` (exhaustive markers skipped, not claimed run).

## Workspace and artifacts

```
research/aalpy-eval/
  upstream/                 pinned AALpy clone (gitignored, commit f4cf6d6)
  harness/core.py           generic reset/available_actions/step/observe bridge, EnvSUL, budgets, oracles, model I/O, audits
  environments/             frozen REALITY-QUAL worlds (sha256 recorded), 36-instance suite, hidden envs, scaling envs
  experiments/              exp_native.py, exp_a.py … exp_m.py
  learned_models/           A/ (Test A), B?, E/, J/, L/ JSON models and translated specs
  results/                  machine-readable JSON results, native pytest output, provenance.json, api_inventory.json
  traces/A/                 compressed L* membership query logs for completed Test A environments
  reports/                  this report + 14 focused reports
```

All experiment scripts are reproducible from `research/aalpy-eval/` with `PYTHONPATH=. /Users/harshvardhansinghshekhawat/aalpy-research-20261214/venv-aalpy/bin/python experiments/<script>.py`. Full provenance and hashes are in `results/provenance.json`; frozen worlds hash `3854d816…3a551e`; upstream API inventory in `results/api_inventory.json`. Recorded experiment totals are small (Test A all 36 runs 7.17 s wall; Test C 2.21 s; Test F 0.83 s; etc.). Runs were short CPU-bound and deterministic-seeded; concurrent research agents were active on the same host, so isolated timings described here may include mild shared-host scheduling noise. No full 235-minute budget was required by the measured script runtimes; all required experiments A–M were executed rather than skipped.

## Executive answers (evidence-backed)

1. **Can AALpy discover unfamiliar environmental behavior?** Partially: for finite deterministic small-alphabet systems it learned 19/36 suite models with ≥95% held-out accuracy (17/22 in the finite-small ≤8-symbol scope = 77.3%); all models returned in the generous run were ≥95% accurate. It failed/aborted on unbounded, large, frozen full-interface, and nondeterministic environments (17 budget aborts + 1 native `NonDeterminismError`). **Yes within a narrow scope; no generally.** Rating 6/10.
2. **How much information must be supplied manually?** Most of the interface: input alphabet, grounded parameterized actions, observation projection/encoding, reset behavior, and state abstraction are manual. No native action discovery/state abstraction; condition C is missing. Our bridge contains no transition rules, but the interface itself is a manual knowledge adapter. Rating 3/10 autonomy.
3. **How many real observations does it require?** For small deterministic examples: 278–1,272 actions for 3–9 state worlds, 5,496–10,155 for 28–42-state resource worlds, 20,700 for a 100-state ring, 30,000 cap exceeded at 1,000 states or 8 binary variables or 128-action alphabet. Active KV/L# needed ~500 actions to reach ≥95% where random traces needed 1,000 or failed; only ~2× reduction vs random, not 3×. Hidden long delays require much more/targeted tests. Rating 5/10 efficiency.
4. **Can it automatically discover hidden behavioral states?** Only when they are observable-distinguishable and tests reach them: exact 4/4, 10/10, 16/16 states for hidden-after-3, hidden resource mode, transaction history; unobservable hidden counter correctly merged to 1 state. Threshold 7/10 and delayed-effect envs underfit to 1–2 states under the tested oracle/budget despite true minimal states 8/11/20, with false counterfactual predictions. Rating 6/10 for easily distinguishable states; 3/10 for long/rare hidden states.
5. **Can it discover genuinely transferable mechanisms?** No native mechanism/rule transfer. Native Adaptive L# reference reuse cut actions 42–52% (1.44–1.78×) on compatible parameter/dependency shifts and made a 2-file target learnable; raw L* sample reuse across changed environments caused `NonDeterminismError` and bad models; filtered component reuse gave only 1–8% or failed. No decomposition into reusable local rules. Rating 4/10 transfer, 2/10 mechanism extraction.
6. **Can it proactively invalidate incorrect adapters?** Yes within scoped testing: 21/21 invalid adapter cases detected by random-walk/randomized-Wp/state-prefix at 250 real probes (0/9 false rejections); W/Wp variants detected 71%, random-W 90%. Stale polarity cex found in ~1.9 probes (`["inc"]`). Caveats: small 7-case set, not production adapters, hard delayed mechanisms can be missed. Rating 7.5/10 as falsification engine.
7. **Which counterexample strategy is most efficient?** Best detection rate at 250-action budget: `random_w_method`, `random_wp_method`, `state_prefix` (87.5% each in Test C; 100% in Test D); shortest cexes when completed: `wp_method`/`w_method` (mean len ~3, min 2; Test D min 1, mean 2.6); low-action detections: `random_word`/`transition_focus` ~34–35 actions when they detect; `kway`/W-method CPU-heavy and budget-fragile. No single oracle dominates; use a portfolio. Rating 7/10.
8. **How long do learned models remain accurate?** Frozen exact models: 100% for all tested horizons 1/10/100/1,000/10,000 across 5 environments/seeds. Stale polarity model: error by step 4, accuracy ~38% at 10k; omitted cooldown model: 99.7% at 10k but 0/3 complete trajectories and known cex missed. Closed-loop refinement recovered polarity to 100% for ~619 actions; cooldown post-refinement 99.83–100% for ~691–694 actions. Rating 8/10 exact static; 3/10 after unmonitored drift.
9. **Can incorrect models be accepted without detection?** Yes: hidden-threshold-7 model (1 state vs 8) accepted with no abort after 42 actions and 99.9% random held-out accuracy; hidden-cooldown wrong model missed by all 12 oracles in 24 attempts at 250 actions despite known length-5 cex; stale polarity model had 60.1% silent hallucination when not revalidated; removed action undetectable by conformance alone. Rating 7/10 risk severity (high).
10. **Can it discover hidden environmental changes?** Conformance detected 6/7 drift classes (polarity, hidden states, threshold, added precondition, new outputs, modified transition) at 83–100% per-oracle attempts, often in 1.5–58 actions; removed action 0% via oracles but caught by explicit interface diff. Aggregate conformance-only 83.3%, combined 100% (target 90% PARTIAL). Adaptive reference reuse cut relearning 29–62% with 100% post-change accuracy. Rating 7/10 with interface diff.
11. **How severe is state explosion?** Severe for explicit automata: state count 10/100 learned (495/20,700 actions), 1,000/10,000 aborted; alphabet 2/8/32 learned (156–11,369 actions), 128 aborted at 9 MiB traced memory; binary variables 2/4 (4/16 states) learned, 8+ (≥256 states) aborted, 32 variables = 4.29×10⁹ states; dependency depth 5/10/50 underfit unless walks adapted (depth 5 fixed, 10/50 still failed at 30k actions). Rating 2/10 scalability; practical limit tens–hundreds of states, few independent variables.
12. **Can it learn complex software behavior economically?** Not generally. Test A 19/36 usable, 18 complete; learning was fast for completed models (sub-ms–20 ms) but verification required 3,000 real actions and break-even was 16,600–81,900 predictions; 17 failed runs consumed up to 20,000 actions each (397,526 total across suite); end-to-end 3× cost reduction not demonstrated. No native discovery of complex software/parameterized rules. Rating 4/10 economics, 3/10 complex software.
13. **Can learned models be compiled into our Rust engine?** Partially via a proof-of-concept converter: small models (4–30 states) compile into Graph IR and match original model + independent env outputs; translation expands to nested-if lookup tables (38.7 KB for 30 states, ~191–215 bytes/transition); an 80-state model fails compile with `expression token limit exceeded`; no production core changes. Rating 5/10 for tiny models, 2/10 for scalable mechanism compilation.
14. **Can it generate reliable RL experiences?** Only with external validated semantics. Exact models had 100% observation/reward/termination match in 200×30 validation, but diversity was 44–57% of transitions and every omission/defect class produced reward hacking (+2–3 return gaps; 62.8% reward mapping mismatch, proxy plan suboptimal by 7). AALpy has no native reward/terminal/action-mask/provenance. Rating 6/10 as simulator with wrapper; 2/10 standalone.
15. **Which SafeDecisions problems does it solve without an LLM?** Scoped adapter falsification/counterexample search (strongest), bounded active experimentation, small deterministic behavioral model construction, drift detection with interface diff + periodic conformance, provisional adapter validation. It does not solve unknown vocabulary/action/state discovery, compact causal rule learning, large/compositional state explosion, general software understanding, stochastic guarantee, RL semantics, or reliable transfer.

## Qualification targets

| Dimension | Target | Measured | Status |
|---|---:|---|---|
| Supported unfamiliar world construction | 80% | 19/36 = 52.8% overall; 17/22 = 77.3% in finite-small ≤8-symbol scope | **FAIL/PARTIAL (narrow scope near-pass)** |
| Accepted transition accuracy | 95% | 19/19 returned models ≥95% held-out (18 complete ≥99%) | **PASS within returned/usable scope** |
| Acceptance coverage | 80% | Not meaningful natively (complete models emit 100%; incomplete 10%-drop 73.7%, 50%-drop 0%; suite model availability 52.8%) | **PARTIAL/FAIL** |
| Counterfactual accuracy | 95% | Exact hidden models 100%; underfit hidden7/rare10/delayed 86.8%/92.4%/64.3%; unobservable 100% | **PARTIAL/FAIL overall** |
| Observation reduction vs random | 3× | ~2× on fs/db/swe; worse on hidden; L*/KV/L# mix | **FAIL** |
| Incorrect adapter detection | 95% | 21/21 = 100% for 3 oracles; 71–90% for others (7-case set, 3 seeds) | **PASS scoped (small sample)** |
| Complete 100-step fidelity | 98% | 6/7 stress+exact cases complete-fraction average 85.7%; exact scope 100% | **FAIL overall / PASS exact scope** |
| Complete 1,000-step fidelity | 95% | average ≈81%; exact scope 100%; dist model complete-fraction 0.667; polarity 0 | **FAIL overall / PASS exact scope** |
| Complete 10,000-step fidelity | 90% | average ≈71%; exact scope 100%; dist 0; polarity 0 | **FAIL overall / PASS exact scope** |
| Silent hallucinations | <1% | exact 0%; hidden7 0.09% (<1% passes but structurally wrong); rare10 0%; delayed 1.11%; dist 0.023%; stale polarity 60.1% | **FAIL overall; PASS only clean/verified models** |
| Hidden change detection | 90% | conformance-only 83.3%; with interface diff 7/7 = 100% | **PARTIAL/PASS with guard** |
| Transfer observation reduction | 2× | 1.44–1.78× with Adaptive L# references; stale samples crash | **PARTIAL/FAIL** |
| End-to-end cost reduction | 3× | Break-even 16.6k–81.9k predictions after verification; ~2–5× per-step model vs env only | **FAIL/PARTIAL (amortized only)** |

Every unsupported class — unbounded state, large/compositional states, large grounded alphabets, nondeterministic SUL under deterministic L*, stochastic under deterministic L*, unknown action/state discovery, native RL semantics, native compact rule extraction — is reported separately, not counted as success.

## Failure highlights

`reports/AALPY_FAILURE_ATLAS.md` documents 12 failure families with environment/seed, reproduction command, expected/actual, first divergence, hypothesis, counterexample, query history, source lines, root cause, consequences, minimal correction, and classification (implementation, algorithmic, modeling, resource, information). Highest-impact:
- **F-03/F-04**: bounded/weak oracles produce confident underfit hidden-state models and miss a known 5-step delayed-effect cex (0/24 detections).
- **F-05/F-07**: `CacheSUL` trusts stale samples (native `NonDeterminismError`, poisoned models); stale polarity drift yields 60.1% silent hallucinations.
- **F-06**: removed actions are invisible to conformance oracles.
- **F-08/F-09**: no reward/terminal/action-mask semantics (RL reward hacking) and Graph IR lookup expansion/token-limit failure.
- **F-10**: explicit-state and alphabet explosions stop scaling at 100 states/4 switches/32 alphabet symbols within 30k actions.

## Final verdict

**CONDITIONAL GO — narrow research/controlled-validation scope only; NO GO for production integration.** AALpy is a reliable zero-token deterministic **counterexample/falsification and small-model discovery component**, not the missing general environmental-intelligence or causal-rule engine. Adopt only with explicit interface/action/observation adapters, hard real-action/time/memory budgets, oracle portfolios, interface-diff drift guards, provenance/uncertainty wrappers, and independent validation. Do not integrate into the production Rust simulation core before those guards and broader qualification; no paid inference or GPU is needed for the supported scope.
