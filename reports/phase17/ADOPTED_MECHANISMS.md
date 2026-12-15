# Adopted, Adapted and Rejected Mechanisms

## Priority rule

Research branch reports were inspected, including master reports, architecture,
failure atlases, raw results and adoption recommendations. Upstream code was not
blindly merged and no upstream implementation was copied.

## From AALpy (branch `research/aalpy-independent-evaluation`, `99d9a20`)

**Adopted/adapted:** active membership-query-style probing; counterexample-guided
behavioral refinement (CEGIS loop); deterministic conformance strategy portfolio
(random, bounded short-word conformance, context-coverage/info-gain hybrid); targeted
state-prefix exploration; bounded hidden-change revalidation; scoped falsification
(no universal-equivalence claim).

**Not adopted:** unrestricted explicit-state enumeration as general representation.
Evidence: AALpy's explicit automata failed/unscaled on larger states/alphabet; our
Test H confirms: explicit enumeration hit action/state caps at 4 independent variables;
compact synthesis reached 98% accuracy at 4 variables with 2,860× fewer representation
bytes conceptually (tabular vs compact expressions) and terminated at 8 variables.

**Evidence basis:** AALpy 19/36 worlds ≥95%, 17/22 small finite scope; strong
falsification 21/21 invalid cases; rare delayed missed; explicit-state scalability limit.

## From WorldCoder (branch `research/worldcoder-independent-evaluation`, `ee221ae`)

**Adopted/adapted:** compact executable transition rules; program-like inspectable
rule representation; counterexample-driven revision; reuse of individual mechanisms;
evaluation of candidates against experience; contradiction invalidation.

**Not adopted:** optimistic predictions as fact; repeated full-program LLM synthesis;
random choice between observationally equivalent hypotheses as trusted prediction;
unvalidated transfer; automatic generated reward admission.

**Evidence basis:** WorldCoder exact programs 100% through 10k steps, partial omitted
mechanisms 0/18 complete, 48% silent hallucination, 20/20 exercised polarity detection
but 0/36 unexercised; transfer caused silent negative transfer.

## From Schema (branch `research/schema-independent-evaluation`, `160ed03`)

**Adopted/adapted:** automatic executable world-model construction; persistent
interaction history; prediction-vs-observation per-step mismatch; mismatch-triggered
correction; versioned model revisions.

**Not adopted:** unbounded context growth; full-history prompt replay; backtest as
proof; single-hypothesis overwrite; generated-code execution; credential exposure or
unrestricted filesystem access. **Schema's generated-code execution infrastructure was
not reused.**

**Evidence basis:** Schema bridge 2/36 primary exact, 76.3% wrong emitted primary,
0/18 sealed; counterexample repairs 4/5 generalized poorly; confirmed sandbox escape;
good provenance/post-action mismatch detection.

## From SafeDecisions baseline (Phase 15, `1da5337`)

Preserved unchanged: Rust simulation core, Graph IR, typed state, incremental
dependency execution, COW branching, snapshot isolation, state hashing, UCS/A* search,
previously verified deterministic mechanisms. Core tests: 68/68 pass; 120/120 learned
models compiled and ran natively; no throughput regression.

## Optional LLM synthesis

Not enabled by default; no paid API allowed. It is a disabled optional hook; all
reported Phase 17 gains are deterministic-only. Any future LLM candidate must be parsed
into the restricted AST and pass independent validation; no host-privileged code
execution is permitted.
