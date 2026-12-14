# AALpy vs SafeDecisions — Compatibility, Economics and Positioning

## SafeDecisions baseline (from frozen Phase 15 reports, commit `1da5337`)

`reports/phase15/FINAL_SCORECARD.md` and `COMPUTE_ECONOMICS.md`: within the adapter-convention family, SafeDecisions achieved 54/60 overall (54/54 supported), 0 false VERIFIED, 0 model tokens/success, wall 0.2724 s/success, CPU 0.2350 s/success, 1.33 physical probes/success, 3.83 physical operations/success, Graph IR lowering 4.81 ms total over 54 requests, mean unit Graph IR ~902 serialized bytes, shared Python process peak ~28,136 KiB. Its main limitation is that human adapters supply vocabulary, artifact conventions, authorized operations and most effect semantics; tests with flipped bindings/unknown structures degraded it. The frozen REALITY-QUAL `World` implementations were reused read-only for this study (sha256 recorded).

Concurrent research artifacts: at read time the WorldCoder research workspace had only an intermediate long-horizon result file and the Schema research workspace only intermediate bridge episodes; neither had a finalized report set, so no matched Schema/WorldCoder numbers are claimed here. Only SafeDecisions declared-Graph-IR numbers are used as the matched declared-model baseline; AALpy numbers are from-scratch learned models on the 36-instance suite.

## Test L: Graph IR translation proof of concept (`results/test_l_compatibility.json`)

A converter (`experiments/exp_l.py`) translated learned Mealy hypotheses to Graph IR v1: state variable `q` (int 0..n−1) tracks hypothesis state, `obs` (int output id) stores the Mealy output; each grounded action effect uses nested `if q == s then target else ...` expressions over pre-state `q`; action-symbol/output-id maps live in the `description` metadata string. Specs were compiled and simulated with the **prebuilt release binary from the frozen evaluation worktree** (`target/release/safedecisions`, commit 1da5337); production core was not modified.

| Learned model | States / transitions | Graph IR bytes | Bytes/transition | Compile | Prefix checks vs original model | Model vs env output accuracy |
|---|---:|---:|---:|---|---:|---:|
| `sm_hidden_after_three` | 4 / 12 | 2,340 | 195 | OK | all 8 prefixes state+obs match | 1.000 |
| `sm_toggle_counter` | 6 / 18 | 3,442 | 191 | OK | all 8 prefixes match | 1.000 |
| `fs_v1_cap3` | 7 / 35 | 6,865 | 196 | OK | all 8 prefixes match | 1.000 |
| `res_v1_cap2` | 30 / 180 | 38,690 | 215 | OK | all 8 prefixes match | 1.000 |
| `dist_v2_delay1` | 80 / 400 | 68,740 | n/a | **FAIL** `expression token limit exceeded` | n/a | n/a |

- Translation is **feasible and behaviorally exact for small models** against both the original learned automaton and the independent environment (state and observation ids matched at every checked prefix).
- It is **not a compact mechanism extraction**: each action becomes a nested-if lookup over every hypothesis state, and every observation becomes an integer id external map. Size grows roughly linearly with `states × actions` (~191–215 bytes/transition); a 30-state model already needs 38.7 KB and an 80-state model fails Graph IR's expression token limit. This is state-table expansion, not causal/rule synthesis. Graph IR has no native Mealy-output/precondition/reward semantics, so rejections become outputs and rewards/terminals would need separate Graph IR variables.
- Conversion limitations: deterministic Mealy only; finite alphabet/state set; no parameterized actions; no uncertainty/provenance; no proof of semantic preservation beyond bounded prefix simulation; no production Rust adapter import.

## Economics (Test K, `results/test_k_economics.json`)

Representative exact models (learning + held-out verification of 3,000 real actions):

| Env | Learn actions | Learn wall | Verify wall (3,000 ops) | Model µs/step | Env µs/step | Break-even predictions (learn+verify) | Serialized JSON bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| toggle counter | 360 | 1.04 ms | 6.02 ms | 0.189 | 0.371 | 38,737 | 1,862 |
| hidden after three | 305 | 0.86 ms | 5.23 ms | 0.185 | 0.356 | 35,549 | 895 |
| fs v1 cap3 | 826 | 3.32 ms | 10.71 ms | 0.214 | 1.058 | 16,621 | 5,960 |
| swe v1 | 1,114 | 3.45 ms | 6.53 ms | 0.194 | 0.447 | 39,560 | 5,773 |
| res v1 cap2 | 6,507 | 19.67 ms | 8.18 ms | 0.201 | 0.541 | 81,914 | 27,163 |

- Learning itself was fast (sub-ms to ~20 ms) for completed models, but **held-out verification costs dominated** the end-to-end cost (3,000 real env actions per model). Break-even versus repeatedly executing the real environment is **16,600–81,900 verified predictions** for these small worlds, after which the ~2–5× per-step model speed advantage pays back. That does not meet a 3× end-to-end cost reduction without amortization.
- Test A aggregate over all 36 runs: 7.17 s wall, 397,526 real actions, 66,305 resets, 65,535 learning queries; 18 completed models: 57,508 real actions, mean 3,195 actions/env, median 0.023 s/env. Cost of the 17 budget failures (17 × up to 20,000 actions) dominated the total; failed/unsupported environments are a real economic burden. Manual interface construction and correction-probe costs are extra (Test D mean probes to detection 11–57 depending on oracle).
- SafeDecisions declared Graph IR is much cheaper per verified task (0.272 s/success, 1.33 probes/success) **because human adapters already encode most semantics**; it is not a from-scratch automata learner. AALpy has zero token/API cost and no LLM dependency, but its construction/verification cost per learned environment is larger than a single declared-model reuse and applies only to small finite deterministic worlds.
- End-to-end 3× cost-reduction target: **FAIL/PARTIAL** (true only after tens of thousands of amortized predictions within narrow scope; verification cost excludes it otherwise).

## Mapping AALpy roles to SafeDecisions problems

| Role | Evidence | Verdict |
|---|---|---|
| Adapter falsification engine | Test D: 100% invalid detection for 3 oracles on 7-case set, 0 false rejection, low probe latency (1.9–57 mean); Test I detects most drift | **ADAPT** (requires adapter→Mealy bridge, budgeted multi-oracle checks, explicit scoped "provisional reuse") |
| Unknown behavior discovery engine | Test A: 19/36 models ≥95% (17/22 finite-small ≤8 symbols); fails unbounded/large/nondeterministic | **ADAPT for small finite deterministic systems only**; **REJECT general claim** |
| Active experimentation engine | Test B/C: KV/L# efficient on small systems, counterexample oracles direct tests; 2× vs random not 3×; hidden long delay missed | **ADAPT** (bounded, oracle portfolio) |
| Drift detection engine | Test I: 6/7 conformance detected; removed action only via interface diff; low latency; adaptive reference reduces relearning | **ADAPT** with mandatory interface diff + periodic revalidation |
| Counterexample generation engine | Test C/D/F/I: short cexes for local defects, explicit length-5 hidden cex found by BFS not native oracles; no minimizer | **ADAPT** (oracle portfolio + explicit minimizer/shrinker missing) |
| Behavioral model supplier (Graph IR) | Test L: compiles/proves small models; 30 states -> 38.7 KB lookup, 80 states fails token limit; no compact rules | **ADAPT for tiny models only; REJECT as scalable mechanism extractor** |
| RL environment supplier | Test M: exact trajectories with external semantics, but reward hacking gaps 2–3 for missing termination/hidden states/preconditions; no native reward/terminal/action mask | **REJECT direct use; ADAPT only as simulator with validated external wrapper** |
| Transferable knowledge | Test H: Adaptive L# refs cut actions 42–52% (1.44–1.78×), stale samples caused Native NonDeterminismError | **ADAPT** reference reuse; **REJECT** raw stale sample cache; no component/rule decomposition natively |

## Bottom line

AALpy is a well-tested, deterministic, CPU-only, zero-token, explicit-state behavioral learner. It supplies a credible **counterexample-driven validation and small-system discovery substrate**, not the missing general environmental intelligence or causal rule inducer. Any integration into SafeDecisions must live **above** the Rust core as an offline/research service that emits bounded hypotheses/counterexamples and never alters the production simulation core before qualification.
