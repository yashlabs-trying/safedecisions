# Research Adoption Matrix

Read-only checkouts (git-ignored) under `upstream/`:

| Repo | Commit | License |
|---|---|---|
| `DeepExperience/agent2world` | `1330f3cde9509f05d204a255f0f7f43208515dce` | LICENSE present |
| `argaman-aloni/sam_learning` | `8487d709a8a641caefab9845ea5207e92fb675c3` | LICENSE present |
| `batfish/batfish` | `842c5fcf62841ec1f137c794945d12944876aa54` | LICENSE present |
| `haotang1995/WorldCoder` | `9d9fc8d55b7537e2cc1e667a13185a0f2c9d9404` | LICENSE present |
| `cedar-policy/cedar` | `9d6290a679674ec03a2aad420dd1b1c05f7b07f6` | LICENSE present |
| `cedar-policy/cedar-spec` | `b182068fb59ab06789b565e177156b7abceeafce` | LICENSE present |

FoundationDB, Sieve, and Vidur were **not cloned** (size/scope); their ideas were
reviewed conceptually and are marked accordingly. No external code was vendored or
linked.

| Technique | Source | Problem | Fit | Complexity | Runtime cost | Deps | Evidence | Simpler alternative | Decision |
|---|---|---|---|---|---|---|---|---|---|
| LLM multi-agent world construction + best-of-N/MCTS consistency | Agent2World (`src/agentic_world_model/*`, `consistency/*`) | Auto-build models from text | Low for core; optional compiler only | High | LLM tokens per build | LLM runtime | Paper | Deterministic importer / manual IR | **REJECT for core; DEFER optional compiler** |
| Adaptive test generation / model repair | Agent2World | Validate synthesized models | Medium | High | LLM-heavy | LLM | Paper | Differential + native oracle (adopted) | **DEFER** |
| Conservative preconditions / effect learning | SAM Learning (`documentation/conditional-sam.md`; PDDL experiments) | Missing action semantics | Medium | High (PDDL-classical assumptions) | Offline learning | None if reimplemented | Formal SAM results | Deterministic extraction (adopted) | **EXPERIMENT then DEFER** (see `ACTION_MODEL_LEARNING.md`) |
| Normalised config IR + differential change analysis | Batfish (`projects/{batfish,common,symbolic,question}`) | Predict infrastructure changes | High conceptually | High for full parser | Offline | JVM/Batfish otherwise | Production tool | Small subset importers | **ADOPT CONCEPT, not code** |
| Executable transition synthesis + BFS/MCTS | WorldCoder (`worldcoder/agent/{synthesizer,planner}`) | Model-based planning | Medium | High (LLM synthesis) | LLM build | Python/LLM | Paper | Hand/schema-authored IR + existing search | **REJECT synthesis; ADOPT executable IR + search** |
| Schema validation + differential testing + conservative authorization | Cedar / cedar-spec | Untrusted policy/model changes | High | Medium | Build-time | None | Formal spec/diff testing | Compiler checks + native differential (adopted) | **ADOPT CONCEPT** |
| Deterministic simulation, fault injection, replay | FoundationDB | Validate distributed behavior | Low for current scope | Very high | High | Large C++ stack | Production | Deterministic engine already; receipts later | **REJECT implementation; DEFER faults** |
| Controlled real-system failure traces | Sieve | Trace-driven verification | Low now | High | High | Docker/K8s | Research | Local native oracles | **DEFER** |
| Measured inference performance calibration | Vidur | Accurate GPU/inference models | Not this milestone | High | Profiling | GPU | Paper | None (no GPU infra) | **REJECT for Phase 1** |
| Counterexample-guided abstraction refinement | CEGAR literature | Refine model from spurious errors | Medium (Phase 2) | Very high | Search | SAT/SMT | Classical | Structured discrepancy records now | **DEFER to Phase 2** |

## Smallest adopted set

1. **Deterministic subset importers** (SQLite schema validation; Git branch/file
   projection) rather than LLM synthesis.
2. **Native-oracle differential validation** (execute the same action in the real
   system/isolated copy and compare projections).
3. **Conservative UNKNOWN** on unsupported semantics (triggers, unknown actions).
4. **Existing compiler/search/verification** — no new solver or framework.

No dependency was added to the core engine. The importers are optional Python
preparation/validation tools using only the standard library plus the Git CLI.
