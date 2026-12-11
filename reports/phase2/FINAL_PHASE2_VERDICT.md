# Final Phase 2 Verdict

Baseline: Phase 1 `a737b09`. Phase 2 branch: `phase2/decision-intelligence`.
Core Rust unchanged; all Phase 2 functionality is optional Python preparation/validation.

## A. What was built (retained)

* Relevant-state fingerprints + drift classification (state/structural/semantic/policy).
* Compact verification receipts bound to engine/model/state/action/policy/scope.
* Revalidation + guarded execution (atomic for one SQLite connection; non-atomic Git
  with documented race).
* A cost-based fidelity **policy script** (not a subsystem).
* A real-agent harness over real SQLite/Git with conditions A/B/C/D/F.
* 19-task real-agent benchmark, 25 drift/receipt checks, 25 checks total.
* 19 Phase 2 reports + raw JSON.

Rejected/not retained: advisor mode (no benefit, +43% tokens), per-action guards
(too expensive for cheap actions), causal abstraction (search too small), parallel
search, LLM compiler, extra domains, frameworks/services.

## B. Research learned

* Batfish: snapshot + differential analysis → adopted as relevant fingerprints.
* Cedar: schema/assumption checks, differential tests → adopted; no policy engine.
* FoundationDB: deterministic replay → receipts only; fault injection deferred.
* CEGAR: deferred; discrepancy records are the prerequisite.
* Sieve/Vidur: deferred/rejected for this scope.
* Agent2World/WorldCoder: test models against native execution; synthesis rejected.

## C. Computational improvements

None in the core; the core was deliberately frozen. Optional costs:
* SQLite freshness 0.33 ms, Git 32 ms.
* Guard overhead 53× a SQLite update; 0.6–1.6× a Git commit/merge.
* Model verification is ~2× cheaper than native verification for Git plans; compile
  dominates SQLite.

## D. What became slower

* Advisor mode: +43% tokens, +52% wall time, no success gain.
* Per-action guards: unacceptable for cheap SQLite/Git writes.
* Agent conditions A–D are ~1000× slower than the deterministic planner due to model
  inference; this is a model cost, not a simulator cost.
* Core: **nothing** (unchanged).

## E. Supported environments

* SQLite documented schema subset (integer PK, one FK, CHECK, finite text enum,
  insert/delete/update, FK ON, no triggers) — 40 tasks.
* Git two-worktree, three-file model (modify/revert/commit/merge, protected path,
  clean/no-conflict preconditions) — 40 tasks.
* Unsupported triggers/operations → UNKNOWN.

## F. Does the simulator predict reality?

Within the declared subsets: **yes**.
* 2,935/2,935 success comparisons and 1,169/1,169 state projections matched.
* Held-out: SQLite 630/630 and 91/91; Git 432/432 and 352/352.
* 225 deliberate UNKNOWN transitions from triggers.
* 0 false SAFE.
* Fidelity-discovered defects fixed in Phase 1 (unary fold, slot contract, Git merge).
* Phase 2 added no new fidelity defects; it added stale-state detection.

## G. Does action learning help?

No. Phase 1: deterministic importer 100%; differencing 91.4% with 12 false successes;
exact memorisation 0% coverage. Not resurrected in Phase 2.

## H. Does the product save computation?

* Git: yes (model 0.55 µs vs commit 20.5 ms / merge 54.9 ms; compile 0.36 ms).
* SQLite: no CPU saving (model 17.6 µs vs native 6.2 µs; compile 1.87 ms). Value is
  multi-step planning, not speed.
* Agent: verifier saves 44% native operations at equal success; planner saves 60% and
  all model tokens. Advisor saves nothing and costs more.

## I. Does it improve decision outcomes?

* LLM agent success: **no** (A 8/19, C 8/19, D 8/19, B 7/19).
* Verifier: fewer native attempts, same success, more tokens (+4%); a safety/waste win.
* Deterministic planner: **16/19**, 0 tokens, 60% fewer native ops — the strongest
  decision component. It solves multi-step tasks the model cannot.
* No-plan/UNKNOWN cases (duplicate, trigger, protected) are correctly refused by F.
* No unsafe execution; no false SAFE.

## J. Complexity added

* Rust: **0 lines**, 0 binary growth, 0 dependencies, 0 new modules.
* Python: +1,476 lines (3,606 total optional scripts).
* Maintenance burden is the Python harness/fingerprints, not the engine.

## K. What was removed/rejected

Advisor mode (not recommended), per-step guards, causal abstraction, parallel search,
LLM compiler, action learner, extra domains, HTTP/MCP/framework, dashboards. None was
linked into the core, so no hot-path removal was necessary.

## L. What stops broader adoption

1. Weak local model (0.5B) and no stronger local agent harness.
2. Agent success not improved; deterministic planner already dominates.
3. Git freshness/guard cost (32 ms) and non-atomic execution.
4. SQLite model invariants slower than native.
5. Narrow importers/task count (19 agent tasks, 2 domain shapes).
6. No authenticated receipts or security sandbox.
7. No general native-search baseline (condition G).

## M. What should Phase 3 contain (if any)

1. Stronger local model (≥1.5B quantized) or a real agent harness; re-test C vs A.
2. Implement condition G native search baseline and 60–100 tasks.
3. Git atomic enforcement via ref CAS/expected-old-value.
4. Native/indexed SQLite constraints to make the model cheaper than native.
5. Plan-level receipts integrated into the agent before expensive actions, not per
   cheap step.
6. Only then consider CEGAR/abstraction.

Do not build: more domains, frameworks, per-action guards, LLM synthesis, dashboards.

## Required answers (numbered)

1. **Improve real agents?** Success: no (8 vs 8). Native waste: yes (-44%). Planner:
   yes (16 vs 8).
2. **Benefit most:** multi-step structured tasks (delete ordering, Git commit/merge).
3. **No benefit:** single-step SQLite; advisor; weak-model multi-step.
4. **Planning vs tool validation?** Planning (F 16/19) ≫ verifier (C 8/19).
5. **Deterministic planning replace model?** Yes on these tasks; zero tokens, 2× success.
6. **Multi-fidelity reduce expensive execution?** Yes for Git verification cost; not
   proven end-to-end (no native search baseline).
7. **Tokens saved?** Verifier +4% (no); advisor +43% (worse); planner -100%. 25% target
   **missed** for LLM conditions.
8. **Native operations avoided?** C -44% vs A; F -60%.
9. **Wall-time improvement?** C 10%; F ~99.8%; D slower 36%.
10. **CPU per success?** Wall 47.7 s (C), 53.4 s (A), ~0.06 s (F); CPU-seconds higher
    (4 threads), not fully instrumented.
11. **Initialization cost?** Compile 0.36–1.87 ms/task; model load ~20 s/session.
12. **Break-even?** Git: one commit; SQLite: not on CPU; model inference dominates agent.
13. **Dominant bottleneck?** Local model inference (agent); Git native actions; SQLite
    invariants.
14. **Prediction accuracy?** 100% within declared subsets (2,935/2,935).
15. **Unsafe actions detected?** 28 verifier rejections; 25 invalid native attempts in A.
16. **Unsafe executed?** 0.
17. **False SAFE?** 0.
18. **Missed relevant drift?** 0/11.
19. **Stale receipts rejected?** 5/5.
20. **Concurrency limits?** SQLite atomic for one connection; Git non-atomic race.
21. **UNKNOWN rate?** 1/19 agent tasks (trigger); 225/1,800 SQLite fidelity samples;
    28/63 verifier decisions rejected (UNSAFE+UNKNOWN combined).
22. **Production lines added?** 0 Rust; +1,476 Python.
23. **Unnecessary lines removed?** 0 core; no rejected experiment was in the core.
24. **Dependencies added?** 0.
25. **Slower?** Advisor, per-action guards, SQLite model, model-driven agents vs planner.
26. **More complicated?** Optional Python tooling (3.6k lines), not the engine.
27. **Mechanisms rejected?** Advisor, per-step guards, abstraction, parallel search,
    CEGAR, LLM compiler, extra domains.
28. **Should remain optional?** Fingerprints, receipts, guards, router, agent harness.
29. **Substantially more useful than Phase 1?** For safety/evidence: yes
    (drift/receipts/real-agent evidence). For agent decision quality: **no**.
30. **Benefit justify complexity?** For drift/receipts and planner: yes. For the
    LLM-agent integration as tested: no.
31. **Strongest verified advantage?** Deterministic plan+verify+drift/receipts on
    structured, expensive-action tasks at zero model tokens.
32. **Strongest real use case?** Multi-step Git/DB migration decisions where native
    actions are expensive and constraints are explicit.
33. **Broader adoption blocked by?** Weak model, narrow importers, non-atomic Git,
    small benchmark, no production containment.
34. **Before production?** Stronger agent evidence, real importers/fidelity, atomic
    enforcement, 60–100 tasks, security boundary, drift for real systems.
35. **Avoid next?** More domains/frameworks, per-step guards, LLM synthesis,
    abstraction without evidence, dashboards.

## Subsystem gates and readiness

| Subsystem | Status | Score |
|---|---|---:|
| Core computational engine | **GO** | 7/10 |
| Simulation performance | **CONDITIONAL GO** | 7/10 |
| World-model fidelity | **CONDITIONAL GO** (narrow subset, 100%) | 6/10 |
| State freshness | **GO** (declared scope) | 8/10 |
| Verification receipts | **GO** (local integrity; not auth) | 7/10 |
| Execution enforcement | **CONDITIONAL GO** (SQLite atomic; Git race; cost) | 5/10 |
| Agent usefulness | **CONDITIONAL GO for verifier; NO GO for advisor** | 4/10 |
| Token efficiency | **NO GO** (target missed) | 3/10 |
| End-to-end economics | **CONDITIONAL GO** (Git strong; SQLite/agent weak) | 5/10 |
| Maintainability | **CONDITIONAL GO** (core clean; Python heavy) | 6/10 |
| Production readiness | **NO GO** | 3/10 |

## Primary question

**Does SafeDecisions allow AI agents to make measurably better decisions at a lower
total computational cost, without an unnecessarily complicated system?**

**Not demonstrated.** With a 0.5B local model, the SafeDecisions verifier did not
improve task success; it reduced native attempts by 44% at +4% tokens. The advisor made
tokens 43% worse with no gain. The deterministic planner (no LLM) was dramatically
better and cheaper (16/19, 0 tokens, 60% fewer native ops). Therefore the product's
verified value is **decision verification, waste reduction, drift/receipt safety, and
deterministic planning for structured expensive-action tasks**—not improving a weak
LLM agent's decisions.

Relative to Phase 1, the system is more useful for safety/evidence but not for agent
decision quality. The responsible integration is: keep the planner and verifier,
remove the advisor from the recommended path, do not run guards per cheap action, and
require a stronger local agent before claiming agent improvement.

**Phase 2 stops here.** No Phase 3 work is started. No external push is performed;
validated results are committed locally on `phase2/decision-intelligence`.
