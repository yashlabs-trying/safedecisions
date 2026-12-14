# AALpy Adoption Recommendation

## Verdict

**CONDITIONAL GO** for a narrow, offline research/validation role: AALpy can serve as a **counterexample-driven falsification and active-experimentation engine** for small, finite, deterministic, small-alphabet behavioral models (and stochastic SMM/MDP with distributional auditing) when embedded above the SafeDecisions Rust core with explicit real-action budgets, manual alphabet/observation adapters, and periodic/interface drift checks.

**NO GO** for production integration as a general environmental-intelligence or model-supplier engine, for replacing language-model reasoning, for unbounded/large/compositional systems, or for direct RL environment use without additional validated semantics. Do not integrate into the production simulation core before the guards below are implemented and qualified.

## Candidate mechanisms

| Candidate mechanism | Decision | Evidence / boundary |
|---|---|---|
| AALpy L*/KV/L# active learning on small deterministic Mealy/Moore/DFA environments | **ADAPT** | Native 100% exact on small examples; Test A 17/22 finite-small ≤8 symbols ≥95%, but only 19/36 overall and 17 budget failures; KV/L# more action-efficient than L* in Test B |
| AALpy native equivalence oracles (random-walk, randomized Wp/W, state-prefix, Wp) as falsification checkers | **ADOPT** (as a portfolio, scoped) | Test D 100% invalid detection with random-walk/randomized-Wp/state-prefix, 0% false rejection; Test C best 87.5% across all defect classes; no oracle alone solves rare hidden delays |
| W-method / Wp-method formal conformance guarantees | **ADAPT** with explicit state bound | Guarantees hold only if true state count ≤ `m` and full suite executes; budget aborts and hidden cooldown case violate assumptions; no native cex minimizer |
| Adaptive L# reference-based transfer | **ADAPT** | 42–52% action reduction (1.44–1.78×) on compatible parameter/dependency shifts; makes 2-file target learnable; not causal transfer; requires revalidation |
| L* `samples` cache / raw trace reuse across environments | **REJECT** | Stale/incompatible cached observations caused native `NonDeterminismError` in 3–103 actions and poisoned models (accuracy 0.77–0.96); polarity drift stale reuse failed after 1 action |
| Component/rule decomposition & reusable local models | **INSUFFICIENT EVIDENCE / research opportunity** | Not implemented upstream; filtered trace experiment gave 1–8% savings or failed; no native compositional/rule synthesis |
| DirectMealy→Graph IR translation for tiny learned models | **ADAPT** (bounded POC only) | Exact prefix checks pass; 30 states -> 38.7 KB lookup, 80 states fails Graph IR token limit; not compact mechanism extraction; production core untouched |
| AALpy automata as RL environment | **REJECT** direct; **ADAPT** with external validated wrapper | Exact trajectories when reward/terminal supplied, but missing termination/hidden states/preconditions/unmodeled constraints produced +2–3 reward-hacking gaps; wrong reward mapping 62.8% mismatch |
| AALpy deterministic L* on stochastic/nondeterministic environments | **REJECT** | Native `NonDeterminismError`; separate SMM/MDP/ONFSM learners required; SMM distributional mean TV 0.0081, max 0.109, calibration gap 0.013 |
| AALpy as general unknown action/state discovery | **REJECT** | Manual action alphabet, parameter grounding and observation projection required (Test A condition C missing) |
| Unbounded/large/compositional state spaces | **REJECT** for explicit automata | Test J: state ≥1,000, independent variables ≥8, alphabet ≥128 aborted at 30k actions; 32 binary variables = 4.29×10⁹ states; no factorization upstream |

## Required guards before any controlled integration

1. Keep the Rust simulation core and frozen REALITY-QUAL datasets untouched; run AALpy only in an isolated research process with its own virtual environment and pinned upstream commit.
2. Declare the supported scope explicitly: finite, deterministic (or audited stochastic), bounded alphabet, explicit observation abstraction; reject or mark unsupported unbounded/large/nondeterministic/parameterized environments.
3. Account **all real environment actions** including equivalence-oracle steps, resets, verification, refinement, and failed attempts; enforce hard action/time/memory caps and preserve query/counterexample traces.
4. Never interpret oracle `None` as equivalence: report bounded evidence only; use an oracle portfolio and report coverage/remaining undetected error risk; W-method only with a justified state bound.
5. Add an explicit interface diff (model alphabet vs environment available actions) and revision/provenance check; invalidate models on action removal, output/schema change, or drift.
6. Add a research uncertainty/acceptance layer (observed transitions, abstention coverage, silent-hallucination accounting); understand this is an extension, not AALpy native.
7. For any RL use, supply and independently validate reward, terminal, action-mask and constraint semantics; forbid training directly on raw automata.
8. For adapter falsification, adopt scoped provisional-reuse semantics: reject/refine on counterexample; otherwise permit only within the tested budget/interface scope; log minimal counterexample and probe cost.

## What AALpy solves without an LLM

It solves **bounded deterministic behavioral inference and counterexample search on small systems**: native symbolic active learning is zero-token, CPU-only, fast for small models, and effective at finding local adapter defects and producing minimal-ish counterexamples. It does **not** solve automatic vocabulary/state abstraction, compact causal rule induction, large compositional state explosion, stochastic uncertainty guarantees, drift adaptation without full relearning, RL semantics, or general software/environmental understanding without an LLM or symbolic/human adapter. Overall evidence rating: **6/10 as a scoped deterministic falsification/experimentation engine; 3–4/10 as a general world-model or RL engine; 2–3/10 as a scalable causal mechanism learner.**
