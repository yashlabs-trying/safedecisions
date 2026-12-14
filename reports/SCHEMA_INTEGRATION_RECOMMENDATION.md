# Schema Integration Recommendation

**Purpose:** Decide which Schema mechanisms deserve adoption into SafeDecisions, after the independent evaluation. No integration was implemented.

---

## 1. Mechanism-by-mechanism decisions

### 1. Executable world-model synthesis — **ADAPT**

- **Problem solved:** SafeDecisions requires a human-written Graph IR; Schema lets a coding model synthesize executable transition code from observations. Native cleared 1–2 ARC levels in 30–40 actions; bridge solved 4/7 selected dev worlds at 32 actions/4 turns and matched 10,000 held-out steps.
- **Does it genuinely work?** Partially: strong when interactions cover the mechanism and the coding model is capable; bridge primary success only 2/36 at 12 actions; sealed extended 0/3; backtest-100% models can fail held-out immediately.
- **Cost:** High: 72 calls / 609k input tokens / ~864 s for 36 primary envs; 28 calls / 249k input / ~319 s for 7 extended; native 21.6M input tokens for 3 partial ARC games.
- **Failure modes:** overfit to observed history, missing hidden state/conditional branches, single hypothesis, no UNKNOWN, model/provider dependence (gpt-6.2-sol solved 0/2 where gpt-6.3-astra solved 2/2 at 32/4).
- **Without frontier LLM?** Likely substantially weaker; no deterministic rule learner in Schema. A small/cheap model may still synthesize simple rules but this was not demonstrated; gpt-6.2-sol failed in our small test.
- **Fit with Rust Graph IR:** **Good as a front-end only if mediated by a validated compiler.** Generated Python must be translated/type-checked into finite, bounded IR or run in a sandbox; do not execute arbitrary Python in the core process.
- **Simpler alternative:** constrained DSL/schema induction with an LLM proposing candidate rules in SafeDecisions IR, deterministic backtest/validation. Prefer this to open-ended Python.
- **Verdict:** ADAPT — use Schema-style synthesis as a **hypothesis generator**, not as trusted model truth.

### 2. Persistent interaction history / provenance — **ADOPT**

- **Problem:** SafeDecisions lacked ideas to retain raw interaction traces and model revisions; Schema records `events.jsonl`, per-turn git commits, snapshots, notes, usage events.
- **Works?** Yes, demonstrated in all native traces (7–24 commits/run, level snapshots, replayable events). Independent bridge also stores history.
- **Cost:** Low (storage; events/rollout can grow large—manage with caps/compaction).
- **Failure modes:** context/history grows unbounded and is replayed in conversation (sc25 17.7M cumulative input tokens); tool outputs can contain secrets if not filtered.
- **Without frontier LLM?** Yes, deterministic.
- **Fit:** Directly compatible; add an evidence/manifest layer to SafeDecisions.
- **Simpler alternative:** existing event logging plus content-addressed snapshots; adopt Schema's commit/tag pattern.

### 3. Counterexample-driven discovery — **ADAPT**

- **Problem:** SafeDecisions has no loop from prediction mismatch back to model repair; Schema does (execute → mismatch → backtest → edit).
- **Works?** Mechanism works: native detected all executed mispredictions (4/30, 8/30, 18/40); bridge drift detected 4/4 after 1–8 actions; repairs fixed backtest 5/5. **But** repair generalization only 4/5 in counterexample test and 0/4 in drift test at 100-step heldout; one repair fit history yet failed heldout.
- **Cost:** Each repair is a model call (5 repairs 47.5k input, 59 s) and can mislead.
- **Failure modes:** fitting counterexample only; no localization of causal rule; no regression suite; one action already physically executed.
- **Without frontier LLM?** Can be deterministic if revision is constrained to typed rule edits; open-ended code repair depends on LLM.
- **Fit:** Excellent fit to SafeDecisions' rule-level model if augmented with candidate rule localization, pre/postconditions, and validation. Keep model hypotheses multiple; don't overwrite immediately.
- **Simpler alternative:** maintain explicit hypothesis set + deterministic consistency checks; LLM proposes minimal rule edits.

### 4. Adaptive state representation — **ADAPT**

- **Problem:** SafeDecisions IR requires declared state variables; Schema allows stateful `predict(state, obs, action)` with arbitrary state.
- **Works?** Some: bridge extended solved stateful hidden-mechanism worlds (databases/filesystem/resource/distributed) at 32 actions; primary low-budget failed; schema itself does not systematically discover state variables—the LLM chooses them.
- **Cost:** LLM synthesis cost; risk of runaway state/incorrect abstraction.
- **Failure modes:** hidden state omitted (`unknown_state_machine`); predictions depend on unreachable histories; no state invariant/typing.
- **Without LLM?** Need symbolic state-discovery algorithms; not present.
- **Fit:** SafeDecisions can already represent finite hidden state as state variables; add a translation layer from proposed hidden-state model to typed IR, plus consistency checks.
- **Simpler alternative:** bounded finite-state hypothesis enumeration for small domains; use LLM only to propose variable decompositions.

### 5. Program backtesting — **ADAPT (as regression test), REJECT as verification of truth**

- **Problem:** SafeDecisions needs a way to check a proposed model against recorded history; Schema's backtest is implemented and useful.
- **Works?** It reliably detects mismatch with recorded transitions (`mechanism_audit` exact/mismatch true). It does **not** establish generalization: primary `filesystem-0` 12/12 → heldout step 2; sealed `software_systems-3` 32/32 → heldout 0%; budget-5 6/6 backtest pass → heldout 0–5%.
- **Cost:** Low compute (model calls only for code); can be slow for large history.
- **Failure modes:** circular verification, history selection bias, overfitting.
- **Without LLM?** Yes deterministic.
- **Fit:** Adopt as regression/consistency check inside a broader validation harness that includes **held-out generated probes**, multiple initial states, and independent execution.
- **Simpler alternative:** existing differential/deterministic test suite over typed IR; add random/coverage-driven held-out validation.

### 6. Active experimentation — **ADAPT**

- **Problem:** SafeDecisions Phase-15 mostly probes all opaque controls; Schema lets the model choose probes based on observations/mismatches.
- **Works?** Native runs chose effective probes; bridge extended succeeded when probes covered hidden mechanisms. But at budget 5/12, models still overfit and heldout failed; no information-gain metric.
- **Cost:** LLM turns; exploration actions can be wasted/repeated (budget curve shows 20 actions capped at 16, no systematic coverage).
- **Failure modes:** no guaranteed coverage, no estimate of remaining uncertainty, no proactive falsification of satisfied hypotheses.
- **Without LLM?** Simple information-gain explorer feasible for small typed worlds; not implemented in Schema.
- **Fit:** High value to SafeDecisions if paired with deterministic coverage/IG planner; LLM proposes experiment classes.
- **Simpler alternative:** coverage-driven active learning over state-action pairs and rule hypotheses.

### 7. Step-by-step execution verification — **ADOPT (with pre-execution guard)**

- **Problem:** SafeDecisions `verify` checks declared model invariants before action but lacks runtime comparison to environment; Schema compares prediction after each action and truncates remaining plan.
- **Works?** Native detection of every executed mismatch; bridge drift detection 4/4; stops further plan actions. But first wrong action is executed; no pre-execution truth, no receipt, no rollback.
- **Cost:** Low per-step if model prediction cheap (native model predict ~ms; SafeDecisions incremental sub-µs/µs).
- **Failure modes:** first wrong action irreversible; generated model check can be wrong/overfit; not a substitute for physical readback.
- **Without LLM?** Yes if model is typed/fast (SafeDecisions executor).
- **Fit:** Very good: SafeDecisions can run a compiled model fast, check against observed state, and abort/quarantine before next action. Add pre-execution allowlist for irreversible ops and receipts.
- **Simpler alternative:** existing `check_plan` plus external fresh observation/timeout; add per-step observe/compare.

### 8. Model correction / revision management — **ADAPT**

- **Problem:** SafeDecisions has no revision loop; Schema keeps one live model and git history.
- **Works?** Functional (edits/deletes; compile failure preserves old model), but repair overfit and no multi-hypothesis/held-out validation.
- **Cost:** Repeated model calls; 5–23 turns; context growth.
- **Failure modes:** regression (new model breaks old rules except backtest), overfit, no causal localization.
- **Without LLM?** Rule-level correction can be deterministic; code correction requires LLM or search.
- **Fit:** Add revision object with hypothesis lineage/evidence, not just file overwrite; require regression + heldout + invariant checks.
- **Simpler alternative:** versioned rule sets + minimal counterexample-guided edits.

### 9. Hypothesis management — **ADAPT / INSUFFICIENT EVIDENCE**

- Schema supports candidate files for backtest but only one live hypothesis; no belief distribution, no competing hypotheses.
- The mission wants multi-hypothesis causal identification; this is absent. Adopt a multi-hypothesis store, not Schema's single model.
- Cost low for data structure; active discrimination policy is the hard part.

### 10. Transferable rule construction — **INSUFFICIENT EVIDENCE / ADAPT**

- Native Schema has no cross-environment transfer. Our bridge transfer extension improved one same-family pair from 19% to 100% heldout; misleading transfer scored 19% (no harm, no benefit). One pair is insufficient; no applicability conditions/evidence/invalidation in upstream.
- Adopt only with explicit applicability metadata, validation probes, and negative-transfer/adversarial reuse tests.

### 11. Sandbox/execution architecture — **REJECT**

- Upstream `CodeWorldModel` restricted builtins is escapeable (read arbitrary file); Codex workdir contains copied auth; `run_shell`/`run_python` allow full shell/network by description; optional `--jail` is Claude-only and not used by default.
- Replace with OS/container isolation, no secrets in workdir, no network, tight syscall/CPU/memory/time limits, and a typed/small DSL for generated rules where possible.

### 12. LLM-only inductive core — **ADAPT selectively**

- Evidence shows model capability matters: `gpt-6.2-sol` solved 0/2 where `gpt-6.3-astra` solved 2/2 on the same dev instances/budget; native and bridge depend on frontier coding models. SafeDecisions should not assume a local Qwen/cheap model matches Schema native behavior. Use LLM for hypothesis proposals; keep deterministic validators/executors/learners for cheap repeated work.

---

## 2. Mapping to SafeDecisions architecture

A prudent layered design (not implemented here):

```
Environment adapter (observations, actions, reset, step, receipts)
        │
        ▼
Observation/history store (event log, versioned receipts, hashes)
        │
        ▼
Hypothesis induction layer (Schema-style LLM proposes candidate rules/state;
                             multiple hypotheses, evidence & applicability)
        │
        ▼
Typed rule compiler / deterministic validation (SafeDecisions Graph IR;
                                                  bounded, total, checked)
        │
        ▼
Backtest + held-out/active validation + invariant/receipt checks
   │ pass                                │ fail / uncertain
   ▼                                     ▼
Fast SafeDecisions executor + planner   UNKNOWN / quarantine / targeted probe
```

Key non-negotiables from our evidence:
1. Never treat history backtest as truth; evaluate on held-out/active probes and multiple initial states.
2. Preserve `UNKNOWN` when evidence does not cover a mechanism; no backtest percentage as confidence.
3. Execute generated code only in a real sandbox; no credentials in workdir; no default full shell/network.
4. Keep SafeDecisions' typed IR and fast executor for validated rules; reject arbitrary Python in the core.
5. Add multi-hypothesis + evidence/applicability metadata before transfer; validate before reuse.
6. Measure construction cost (tokens, calls, wall) and enforce budgets; context compaction is mandatory for long sessions.

---

## 3. Final integration recommendation

**CONDITIONAL GO — adopt selected mechanisms after further qualification.**

Adopt/adapt: executable hypothesis synthesis (as LLM proposal into typed candidate rules), persistent provenance/history, step prediction mismatch detection with pre-execution guard, backtest as regression test, active experimentation augmented with deterministic coverage/information-gain, model revision with evidence lineage, multi-hypothesis store, applicability-conditioned transfer only after validation.

Reject: treating backtest as verification, single unverified live model overwrite, Python restricted-builtins as a security boundary, copied credentials in workdir, default full shell/network tools for generated code, LLM-only uncapped construction.

Do **not** integrate yet. First build the validation/sandbox/multi-hypothesis layer and rerun a matched sealed benchmark; the measured evidence supports the direction, not an immediate merge.
