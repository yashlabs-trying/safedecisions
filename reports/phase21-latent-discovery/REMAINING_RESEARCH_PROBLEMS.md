# Remaining Research Problems

## Single biggest remaining algorithmic bottleneck

**Identifiability-aware hypothesis discrimination and model-version selection.**

D/E can generate the right compact latent family and fit all collected evidence for most deterministic mechanisms; the dominant residual failures after budget 50 are cases where a simpler/wrong latent proxy also fits the evidence and passes the limited fresh-sequence validation suite, then fails independent held-out or 1000-step evaluation (e.g., latch `prev_action_flag`, mode `counter_inc_reset`, delay/modular proxies). At budget 50–100, 6/27 runs are `validated_hypothesis_failed_heldout_fidelity` or validation/equivalence failures; at budget 500, 5 of 27 remain in this class (1 fidelity + 1 equivalence + 1 incomplete + random/stochastic). The next narrow research problem is therefore:

> Given finitely many real interaction experiments and a set of compact latent hypotheses consistent with observed evidence, select experiments and an acceptance certificate that identify the correct predictive mechanism (or its behavioral equivalence class) with calibrated UNKNOWN when the evidence cannot distinguish candidates, and accept a revised model only when it provably improves independent predictive fidelity over the previous validated model.

Concrete sub-problems:

1. **Validation certificates beyond three short sequences.** Require either uniqueness among non-equivalent candidates or a systematic distinguishing suite covering all action pairs/repeats/boundaries (e.g., de Bruijn/adversarial sequences calibrated to the hypothesis variables). Use held-out-style fresh trajectories of meaningful horizon during discovery, and preserve a previous model unless the candidate wins an out-of-sample tournament.
2. **Experiment selection for identifiability.** E's information-gain selection helped only modestly (20 vs 18 at 500; identical through 100). Improve by choosing experiments that separate *behavioral equivalence classes* and directly exercise each latent variable's update/effect, not merely current model signatures; include model-version scoring and stopping rules to avoid wasting actions once hypotheses are equivalent.
3. **Better same-context contradiction discovery for counters.** Hidden counters `bonus`/`phase` still fail `failed_to_recognize_missing_state` because visible trajectories do not repeat a conflicting same-state/action context quickly enough (visible value tends to grow); use history-aware consistency checks (same latent-augmented context/history parity) and targeted threshold-crossing sequences earlier.
4. **Fix implementation defects.**
   - Deferred consistent hypotheses carry stale per-node latent maps; after new nodes are created, fitting them raises `KeyError` (24 runs in internal mode/modular/interacting families). Recompute latent maps against current nodes at fit time.
   - Tighten per-run compute and candidate fitting (2.5 s timeout affected 10 runs; E especially) with lazy model fitting, candidate caching, and early stopping for equivalent/refuted hypotheses.
5. **Explicit stochastic/UNKNOWN and refusal gate.** Ambiguous stochastic environments are 0/3 discovered as expected, but D/E have 0/21 correct whole-model refusals and emit 2,137 false-SAFE predictions on them. Add a stochasticity/unidentifiability test (e.g., repeated same observed context with incompatible outcomes that no deterministic latent candidate explains; residual inconsistency; validation failures) that forces whole-model UNKNOWN instead of partial confident predictions.
6. **Composition of multiple hidden mechanisms.** Interacting hidden variables succeed only 2/4 at budget 500 (two-flags failures include the KeyError bug and proxy selection; flag+counter succeeds). Extend hypothesis library/update composition carefully only after validation is trustworthy; the current issue is selecting wrong pair hypotheses, not merely lacking templates.
7. **Initial-state uncertainty and representational equivalence.** Initial values are enumerated for each template; when multiple initial values remain consistent and experiments cannot distinguish them, preserve uncertainty rather than selecting the simplest arbitrarily.
8. **Long-horizon persistence as a discovery criterion.** 80-step validated discoveries drop from 20 to 13 at 1000 steps for E at budget 500. Discovery certificates should include multi-horizon independent validation (e.g., 250/1000 open-loop) rather than only short fresh sequences.
9. **Counterfactual/negative controls.** Zero false latent inventions on observed controls is encouraging, but controls show slightly lower construction success (24 vs 29/42 for B); incremental partial model/gating should preserve baseline accuracy on fully observable environments.
10. **Benchmark coverage.** Expand hidden mechanisms beyond the current compact library (larger state machines, parameterized/arithmetic hidden state, stochastic but identifiable hidden variables, nested interactions) only after the validation bottleneck is addressed; otherwise larger libraries will increase false-proxy risk.

## What not to do next

- Do not simply add more latent templates without fixing validation/selection; the current library already covers the tested families, and wrong proxies are the bottleneck.
- Do not equate lower coverage/refusal with improved discovery: D/E's genuine gains come with maintained/higher useful coverage; C's lower hallucination via gating does not solve construction.
- Do not adopt whole-environment stress testing indiscriminately; Phase20 already showed its cost/benefit weakness, and Phase21's targeted hypothesis experiments were more useful.
- Do not use held-out evaluation feedback inside discovery; maintain the independent split/freeze/commit protocol.

## Suggested next experiment (narrow)

Fix the deferred-candidate KeyError and implement (a) a hypothesis-version tournament with independent multi-sequence/multi-horizon validation and rollback, (b) a stochasticity/unidentifiability UNKNOWN gate, and (c) information-gain experiment selection that targets behavioral equivalence classes. Re-run the same frozen 36-env benchmark and budgets plus an independent extended held-out set, measuring genuine discovery at 80/250/1000 steps, false-SAFE rate on ambiguous cases, and false latent invention on controls. Primary success criterion: **increase strict 1000-step discovery without increasing false latent invention or false-SAFE on ambiguous environments**.
