# Schema vs SafeDecisions (REALITY-QUAL) Direct Comparison

**SafeDecisions reference:** commit `1da5337` (`codex/phase15-automatic-world-modeling`), REALITY-QUAL results in `research/schema-eval/results/safedecisions_reality_qual_reference.json`; evaluated independently in the prior phase.  
**Schema:** upstream commit `7378c651`; native ARC results + independent 36-world bridge results in `results/`.  
**Matched-subset caveat:** SafeDecisions' executed real/lightweight environments and Schema's native ARC grid games are not the same environments. The closest matched comparison is the 36-world bridge (raw numeric observations/actions across six families), which is **not native Schema**. We do not present unrelated benchmark numbers as an equivalent matched table.

---

## 1. Side-by-side summary

| Dimension | SafeDecisions REALITY-QUAL | Schema native | Schema-style bridge (our extension) | Difference / interpretation |
|---|---|---|---|---|
| **Computational correctness** | 192,000/192,000 independent differential transitions zero mismatch; 3,638 branch steps zero contamination; 975/975 real FS/SQLite/Python steps | Backtest exact/mismatch and BFS verified deterministically; generated code is pure Python; no differential executor suite in upstream | Generated code executed in worker; offline truth comparison used for all results | Both execute what they are given correctly; correctness of the model is separate |
| **Automatic world construction** | Narrow Phase-15 activation grammar: 24/24 calibrated independent fixtures, 19/24 default, 0/12 unfamiliar probes; 0/120 general suite admissible without adapters | 3/3 public ARC games cleared 1–2 levels within 30–40 actions (not full games); no generic families | Primary 36: **2/36 = 5.6%** exact held-out 100+ steps (dev 11.1%, sealed 0%); extended 7: **4/7 = 57.1%** (selected dev 4/4, sealed 0/3) | Schema's LLM induction handles some unfamiliar mechanisms with enough turns; low-budget reliability far below targets. SafeDecisions cannot learn mechanisms outside activation grammar |
| **Unknown mechanism discovery** | None general; fixed scanner + lowering; adapters supply ontology | LLM synthesizes arbitrary Python transition code; discovered rules on ARC; no deterministic guarantee | Hidden mode/trigger/cooldown mechanisms learned in some bridge runs; many overfit/history-only | **Schema genuinely does program induction; SafeDecisions does not** |
| **Minimum observations** | Probe budgets 0/1/5/10/20/50/100: 79.2% at 0–1, 95.8% at 5, 100% at 10 (24 fixtures) | No observation-budget curve; 30–40 actions per game cleared 1–2 levels | Budget curve (6 dev): 0→0%, 5→0%, 20→1/6, 12 subset→0/6, 32 extended→4/7 complete at 100 steps; no 90/95/99 threshold established | Schema needs far more actions on generic worlds; native ARC requires 7–20 actions just for first level; backtest acceptance at 5 observations is misleading |
| **Unseen environment accuracy** | Exact hand-authored models on held-out 6 families: 100% through 10k; automatic constructor unfamiliar: 0% | ARC public games in-distribution; no held-out family test | Sealed 18 primary: 0% exact; extended sealed 0/3 | SafeDecisions wins only when a human writes the exact model; Schema is the only one that tries to induce unseen mechanisms, but sealed reliability is poor |
| **Counterfactual accuracy** | Given exact model: 300/300 correct (including correct refusals); partial 269/300 (9 false accepts); causal discovery absent | Generated model is used for BFS plans/counterfactual rollouts; native planning was exercised; no independent counterfactual accuracy suite | Held-out random action prediction is effectively counterfactual prediction; primary 76.3% wrong, extended 72% correct at 100-step level; repair/drift post-heldout poor | Both rely on model correctness; Schema can revise; SafeDecisions cannot |
| **Long-horizon fidelity (10k)** | Exact declared model: 18/18 complete, 180,000/180,000; partial: 0/18, first error median 3, 99.85% wrong accepted | Not tested frozen 10k; live game only 30–40 actions; 1–2 levels | Primary 36: 2/36 complete 10k, first error median 4; extended 7: 4/7 complete 10k, mean prefix acc 57.2% | Exact model: both exact. Learned model: Schema can sometimes achieve 10k if induction succeeds; SafeDecisions auto-construction cannot produce such models outside its grammar |
| **Silent hallucinations** | 91.03% suite partial / 99.85% long partial wrong accepted; detection recall 0% | Executed-step mispredictions 13/27/45% detected after action; no silent **subsequent** plan actions; first wrong action still executed and accepted | Frozen 36 heldout 100-step: 76.3% wrong emitted (all accepted offline); extended 7: 28% wrong | Schema has real post-action containment, unlike SafeDecisions' 0% detection; neither prevents first wrong action/pre-execution; Schema far less silent after a mismatch |
| **Hidden change detection** | Structural re-scan caught 80/80; hidden polarity flip detected **0/20**, failed 20/20 | Not controlled-tested; reactive mismatch would detect when exercised | Bridge actuator-label swap: **4/4 detected** after 1–8 actions; one wrong action executed; one-shot repair generalized only 2–8% | Schema's per-step prediction check is clearly better at detecting exercised hidden changes; recovery still weak |
| **Knowledge transfer** | Exact-key cache only; invalid transfer 18/24 vs no knowledge 19/24; no applicability/invalidation | **No cross-environment transfer** | Valid transfer `databases-0 → databases-3`: 19% → 100% heldout at same budget; misleading transfer 19%; 1 pair only | Schema has no native transfer; a simple code-reuse extension showed benefit with validation, but applicability/adversarial transfer not implemented |
| **World-model execution speed** | Incremental Rust: 464k FS sim transitions/s; 2.15 µs/transition; dense batch 0.69×; global 2.68× | Generated Python model + backtest/BFS; model predict ~ms/call reported by backtest (small grid), BFS 600 s budget; no independent throughput benchmark | Bridge Python world model offline 10k steps completed in a few seconds per model (not separately benchmarked), subprocess startup dominates per model | SafeDecisions is far faster per transition; Schema's advantage is model acquisition, not execution throughput |
| **Total construction cost** | Phase-15 narrow F: 0.27 s wall/success; manual model authoring/break-even unfavorable for one-offs; native transitions 0 tokens | Native 3 games: 710 s model-turn wall, 21.6M input tokens, 41 turns, no full win; frontier model required | Primary 36: 864 s, 72 calls, 609k input + 11k output tokens, 2/36 exact; extended 7: 319 s, 28 calls, 249k input, 4/7 exact | Schema construction is orders of magnitude more expensive in LLM tokens/time; valid when it eliminates manual model authoring for unfamiliar mechanisms |
| **RL readiness** | No admission/reward validation; 3/3 reward hacks succeed; 0 terminals in corpus; NO GO | No reward channel, no admission/invalidation; strong provenance; NO GO | High held-out error at tight budgets; no reward/terminal channel; no admission; NO GO | Both fail RL readiness; Schema's provenance/executable models are a better starting point |

---

## 2. What Schema does better than SafeDecisions

1. **Induces transition programs from interaction** rather than requiring a hand-authored Graph IR. Native ARC cleared levels; bridge solved hidden mode/trigger/cooldown variants with enough budget.
2. **Executable hypothesis + persistent history** with git snapshots and notes; easier to inspect/revert than a static adapter.
3. **Step-level prediction mismatch detection and plan truncation** — detects executed hidden changes after one action; SafeDecisions' structural re-scan missed hidden actuator encoding 20/20.
4. **Stateful model contract** permits hidden state and per-level initialization; SafeDecisions' IR can encode state variables but cannot infer them.
5. **Counterexample signal directly reaches the synthesizer**; revision loop exists. SafeDecisions has no model-revision loop at all.
6. **BFS/A\* inside generated model** can plan from learned rules; SafeDecisions planner is stronger/faster but only over declared IR.

## 3. What SafeDecisions does better than Schema

1. **Deterministic, typed, fast execution** of supplied models; 10k steps in milliseconds vs Schema's Python model + LLM cost.
2. **Independent differential correctness/edge hardening** (bounds, overflow, simultaneous updates, COW, verification) with formal semantics; Schema's generated code has no type/bounds/invariant guarantees.
3. **Safe fail-closed semantics for unmodeled/budget limits** (UNKNOWN, counterexample traces); Schema has no UNKNOWN/confidence and may claim backtest success incorrectly.
4. **No LLM/token cost per transition**; Schema requires a frontier coding model for every adaptation/repair turn.
5. **Narrow but reliable adapter discipline** (bounded files, no arbitrary code execution); Schema's security is much weaker (sandbox escape, auth in workdir, full shell).
6. **Controlled real-world adapters** (filesystem/SQLite/Python tests, 975/975 exact) with explicitly bounded scope; Schema native has only ARC/DiG/Maze benchmark adapters.

## 4. Shared unsolved problems

- No calibrated uncertainty / explicit UNKNOWN in learned models.
- No multi-hypothesis causal identification; both commit to a single model.
- No general proactive experiment planner with information-gain guarantees.
- No safe experience admission/quarantine; neither is ready for RL training without external validation.
- No robust cross-family transfer with applicability/invalidation.
- Backtest/history fit is over-trusted by both (SafeDecisions model-relative SAFE; Schema backtest-perfect overfit).
- Cost/benefit of model construction vs direct execution is not favorable for one-off low-volume tasks.
- Real-world long-horizon fidelity far beyond test fixtures is unproven for both.

## 5. Correct interpretation

Schema is **not a replacement for SafeDecisions' deterministic simulation core**; it is a candidate **front-end mechanism discovery layer** whose output must be validated, compiled, and executed by a typed engine. The combined architecture would address the gap identified in REALITY-QUAL: Schema proposes executable mechanisms; SafeDecisions compiles validated mechanisms into fast, bounded, deterministic IR; an independent admission/receipt layer gates real actions and training. Neither component alone satisfies the mission.
