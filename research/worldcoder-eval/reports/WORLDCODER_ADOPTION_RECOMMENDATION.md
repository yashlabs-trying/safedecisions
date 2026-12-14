# WorldCoder Adoption Recommendation and Final Verdict

## 1. Final verdict

**NO GO for integrating WorldCoder into production or any safety/decision-critical path.  
CONDITIONAL GO for adopting selected conceptual mechanisms into SafeDecisions only after deterministic reimplementation + re-qualification.**

WorldCoder demonstrates a useful research idea — executable world models as Python programs with planning and reactive revision — but our independent evaluation found too little reliability, verification, uncertainty representation, transfer validation, and execution safety to adopt as-is. No changes were made to SafeDecisions production code/simulation core.

## 2. Answers to the 14 required final-verdict questions

1. **Can WorldCoder discover unfamiliar environmental rules?** Not reliably. With local $0 LLM and bounded budget it failed native MiniGrid and mostly failed 36 unfamiliar worlds; small causal worlds partially succeeded (counter-threshold 96.7% c/f, delayed 86.7%, hidden precondition 66.7% of emitted). With GPT-4-class provider, capability is unverified locally (BLOCKED). Its mechanism is LLM code generation from examples, not systematic discovery.
2. **How much data does it require?** No robust efficiency advantage demonstrated. Deterministic NN baseline never reached 90% accuracy at ≥80% coverage within 100 observations across 36 worlds; budget 0 is unsupported (assert non-empty experiences); observation efficiency vs random target 3× FAIL. Optimistic planner explores fewer unique state-actions than random while chasing reward. Small causal cases needed as few as 3 targeted boundary observations to eliminate competing thresholds, but WorldCoder does not choose them systematically.
3. **Does it discover causal mechanisms or fit observations?** Primarily fits observed transitions/reward examples via LLM-written code; causal identification is absent. 2–12 competing hypotheses remain consistent after training observations in every category; output is one deterministic program with no ambiguity flag; hidden states/common causes are not represented; counterfactual accuracy below target.
4. **How long does its simulation remain accurate?** Exact frozen programs were 100% accurate through 10,000 transitions (180,000 transitions). Partial/omitted-mechanism programs failed immediately: median first error 2.5 (range 2–4), 0/18 complete at ≥10 steps, wrong accepted 16.77% at 10k, state divergence 30,180 steps. LLM-generated models are not yet reliable enough to freeze for long horizons.
5. **How much does it hallucinate?** 0% on exact frozen models; 48.0% silent hallucination on 3,000 random held-out partial episodes; 16.77% accepted wrong on long partial runs; among 8 defect categories semantic defects had 0% detection and 4.2–100% silent rates (fabricated reward 79.9%, false terminal 100%, incorrect effect 100%). Only structural schema violations are detected (100% error channel).
6. **Can it recognize incomplete knowledge?** No. No confidence/abstention/uncertainty/competing-hypothesis representation; every non-Exception program result is accepted; ties randomly resolved; `reflect_to_plan` can overwrite model without new evidence; no "unknown" state on unobserved mechanisms.
7. **Can it transfer useful mechanisms?** Not at mechanism level in our evidence. Reward-only reuse was stable (100%) in our suite; transition reuse caused silent negative transfer (up to 100% wrong accepted on action rename/polarity; 8–14% wrong on parameter/capacity/domain shifts; dependency change masked 99.7%). Code is copied/edited templates; mission-text similarity is the only reward transfer heuristic.
8. **Can it detect invalid transferred knowledge?** Upstream no (only later contradictions after acting). Our experimental validation gate detected 0–100% depending on type; generic 10 probes false-accepted 83.3% threshold / 66.7% capacity / 100% dependency rewiring. Targeted adaptive distinguishing probes and model-diffing are required.
9. **How much LLM computation does it require?** Native WorldCoder: 2+ LLM calls per synthesis step (more per refinement; refine calls doubled due bug); native bounded run used 6 calls / 17,900 tokens; concise A runs each ~2 calls / ~2–6k tokens, 15–30 s local; no deterministic fallback; $0 only via local model through provider shim; no acceleration/incremental compiled execution. LLM requirements are high relative to finite symbolic worlds; model/provider dependence is severe.
10. **Can it generate trustworthy RL experiences?** No. Exact frozen model yields correct but duplicate/uncertain corpus; partial model 20.9% reward hacks, only 71.5% qualified; unvalidated optimistic model 51.2% false completions, 23.8% reward hacks, 12.4% qualified, 0% contamination detection. No admission/quarantine/filter.
11. **Which SafeDecisions weaknesses does it genuinely solve?** (i) A concrete LLM proposal mechanism for transition/reward code; (ii) online contradiction detection between predictions and new observations (detected 20/20 hidden actuator polarity flips when exercised, vs SafeDecisions 0/20); (iii) conceptual program-as-world-model reuse/editing. Only (ii) is empirically demonstrated as a genuine improvement in our tests, and it is gated/incomplete.
12. **Which mechanisms should we adopt?** Conceptually: executable world-model representation (typed/Graph IR), counterexample-driven reactive+proactive refinement, online prediction/observation discrepancy monitor, program-level reuse with validation gate, optimistic hypotheses quarantined from verified knowledge, LLM only as untrusted proposal generator.
13. **Which mechanisms should we reject?** Unsandboxed in-process `exec` of LLM code; single unvalidated Python program as ground truth; keyword BM25 fake reward as optimism; `refine_to_plan` model edits without evidence; storing/loading arbitrary pickles; hidden-state-free deterministic programs claiming complete semantics; LLM-only provider hardcoding/logit-bias; full-history replay; unvalidated transfer; any RL training on unverified optimistic worlds.
14. **Can useful mechanisms be implemented more cheaply?** Yes — deterministic alternatives are far cheaper: zero-token Rust Graph IR execution (SafeDecisions 192,000 differential transitions zero mismatch, 975/975 real steps), deterministic CEGIS/active automata learning/enumerative DSL synthesis, boundary/rare-state counterexample generation, targeted distinguishing probes (threshold ambiguity eliminated in 3 observations), versioned evidence fingerprints, and BFS/UCS/A* planning. Our proactive/validated extensions ran in seconds and cost zero LLM tokens. Free-form Python synthesis by an LLM is the expensive, least reliable part; reserve it at most for offline hypothesis proposals validated by deterministic tests.

## 3. Mechanism adoption table

| Candidate WorldCoder mechanism | Decision | Rationale / cheapest implementation |
|---|---|---|
| Executable Python world-model code as such | **REJECT** (for production); **ADAPT** concept | Free Python unsafe/untranslatable; adapt to typed Graph IR/DSL with deterministic compiler+verifier |
| LLM transition/reward code synthesis | **ADAPT** | Keep only as untrusted offline proposal generator; require schema validation, sandbox, held-out tests; deterministic synthesis/automata learning primary |
| Bandit search over candidate programs | **ADAPT** | Replace with deterministic CEGIS/candidate lattice with ordered search, versioning, provenance; no random tie choice |
| Evaluator checking stored experiences | **REJECT** as sole check | Only stored-exasync overfits; require independent held-out + boundary + regression suites |
| Reactive contradiction handling via experience buffer | **ADOPT (concept)** | Deterministic discrepancy monitor with explicit UNKNOWN/DRIFT; remove buffer gating; independent re-verification |
| Proactive falsification | **ADOPT (concept, missing upstream)** | Deterministic model-guided boundary/repeated/reordered/rare-state tests; counterexample minimization; our extension proof-of-concept |
| Optimistic exploration via BM25 fake reward | **REJECT** | Keyword reward-chasing; replace with information-gain/active distinguishing objectives |
| `refine_to_plan` optimistic model editing | **REJECT** unless quarantined + validated | Never merge unverified optimistic edits into model/RL; separate hypothesis branch |
| Uncertain/competing hypotheses | **ADOPT (missing upstream)** | Explicit hypothesis set/posterior/abstain; keep consistent alternatives; targeted experiments to disambiguate |
| Program-level knowledge persistence/versioning | **ADAPT** | Content-addressed typed models + evidence hashes + provenance; avoid pickle; invalidate on provider/schema/calibration change |
| Cross-environment transfer by code reuse | **ADAPT** | Explicit capability/action contracts; targeted boundary validation; fail-closed rejection; no raw copy/nearest-mission copying |
| Hidden drift monitoring with re-probe | **ADOPT (concept)** | Fingerprint calibration evidence; detect contradiction; deterministic 3-probe recalibration |
| RL experience corpus from world models | **REJECT** directly; **ADAPT** via verified deterministic rollouts | Only admit independently verified transitions; deduplicate/diversify; reject optimistic hypotheses |
| MCTS planning with model | **REJECT** as sole/native planner for nonterminal tasks | Use SafeDecisions BFS/UCS/A* on Graph IR; MCTS criteria mismatch |
| Native MiniGrid/object API | **REJECT** as general abstraction | Domain-specific; replace with generic schema/typed bridge; keep domain adapters explicit |
| Safe sandbox execution | **ADOPT (required)** | Disposable subprocess/container, OS sandbox, scrubbed env, no network, resource limits, AST/schema validation; upstream lacks it |

## 4. Ratings out of 10 (qualification-based; local $0 LLM limits noted)

| Dimension | Rating /10 | Basis |
|---|---:|---|
| Architecture clarity/compactness | 6.5 | Compact readable 6.4k LOC, clear separation synthesizer/evaluator/world_model/planner; many defects/domain hacks |
| Native runtime/reproducibility | 3.0 | Official requirements fail, sokoban CLI broken, GPT-4/provider hardcoding; core pipeline runs after manual deps |
| Automatic world construction | 3.0 | Local LLM mostly failed 36 worlds/native; small causal cases partially succeed; GPT-4-class untested (BLOCKED) |
| Long-horizon fidelity (given exact model) | 9.0 | 100% through 10k exact; but partial models fail completely (0/18) |
| Long-horizon fidelity (learned/model-gap) | 1.5 | 0/18 complete, first error 2.5, 16.77% wrong accepted |
| Hallucination avoidance/confidence | 1.0 | No uncertainty/abstention; 0% semantic detection; 48% partial silent |
| Causal discovery/ambiguity | 2.0 | No hypothesis maintenance/hidden state; small LLM rule fits only; c/f 40–96.7% subset |
| Proactive falsification/correction | 1.5 | Absent upstream; reactive one-example refinement; narrow patch accepted |
| Transfer/knowledge validity | 2.0 | Silent negative transfer; weak validation; reward-only reuse stable |
| Hidden drift detection | 5.5 | Online monitor detects exercised flips 20/20, but gated/delayed, unexercised invisible, LLM correction |
| RL readiness/safety | 1.0 | 0% contamination detection; optimistic false completions/reward hacks; no admission |
| Security/sandboxing | 1.0 | Arbitrary in-process exec/dill; no isolation |
| Efficiency/cost | 2.5 | LLM calls/tokens high, non-incremental Python planner; exact sandbox tests fast but not production engine |
| Overall readiness | 2.0/10 | Research prototype; no production adoption |

## 5. Proposed minimal corrections before any reconsideration

1. Replace arbitrary Python execution with a constrained typed DSL/Graph IR and a deterministic sandboxed compiler/executor; prohibit I/O/imports; no pickle loads.
2. Add independent held-out/boundary/regression evaluation and explicit uncertainty/abstention/competing-hypothesis tracking; never accept a program on stored experiences alone.
3. Implement proactive deterministic falsification and targeted distinguishing probes; remove buffer gating for contradiction checks; deterministic re-probe correction.
4. Replace BM25 optimism with information-gain/active experiment selection; quarantine optimistic hypotheses and require independent validation before merging into models/RL datasets; add admission/decontamination filters.
5. Make provider/model/tokenizer/base_url configurable, remove GPT-4-only token/logit tools, fix duplicated LLM calls, token-truncation loop, total budget timer, cache keying/provenance; add retry/error handling and request caps inside LLM wrapper.
6. Add transfer validation with explicit capability/schema/action/calibration contracts and fail-closed rejection; recognize negative transfer; version/evidence-fingerprint models.
7. Integrate only validated mechanisms into SafeDecisions Graph IR; rerun the frozen 36-environment suite and all adversarial tests with an authorized capable provider before reconsideration.

**Integration status:** WorldCoder was **not integrated**; SafeDecisions production code, simulation core, main branch, Phase 15 and frozen datasets were untouched. Research artifacts committed locally only (no push/publish).
