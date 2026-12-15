# 08 — Hidden-State Root Cause

## Baseline failure

Phase17-Q authoritative V2 hidden category: **0/20** exact two-trajectory construction. Diagnostic single-schedule visible baseline: 2/20 exact, mean accuracy 87.3%; strict open-loop first errors at steps ~6–56. Hidden kinds fail because internal phase/resource/counter/mode/timer is hidden from `V2World.observe`; constructor only sees visible prefix.

## Exact code response to contradiction

1. `InteractionAdapter` observes only `V2World.observe(full)`; hidden variables are not in the observation tuple.
2. `phase17/model.py:synthesize_world_model` sets `var_names=[f"v{i}"]` for i in range(len(initial)); no latent variable or history state is created.
3. `phase17/learner.py:ExpressionSynthesizer._dedup_features` detects identical observed feature vectors with different targets (`_inconsistent=True`) and returns `FitResult(fitted=False, reason="contradictory observations for same features")`; model unresolved/UNKNOWN. With sparse exploration, conflicting histories are not sampled, so a spurious rule is emitted with status `SUPPORTED_WITHIN_SCOPE`.
4. `Explorer` snapshots full internal state in our BenchAdapter (for fair exploration), but the learner's state representation contains only visible coordinates; restored hidden state changes outcomes unseen by the model.
5. `QualifiedSimulator` trusts `model.metadata["validated"]`, rule status, evidence ids and alternatives; it does not detect missing Markov state or require state-condition evidence coverage. Phase17-Q hidden models were accepted with high coverage and wrong predictions.

## Hidden-state interventions (raw/diag_hidden.json)

| Intervention | Success/20 | Mean accuracy | Notes |
|---|---:|---:|---|
| Observable state only (diagnostic single schedule) | 2 | 87.3% | Phase17-Q two-trajectory authoritative 0/20; sparse spurious SUPPORTED models |
| Expose full latent state (diagnostic oracle; rules still learned automatically) | 15 | 84.6% | 3 UNKNOWN; remaining failures rule synthesis/search |
| Visible + action history k=2 | 0 | 41.5% | 9 timeouts; history features do not recover hidden state |
| Visible + action history k=4 | 1 | 13.9% | 17 timeouts; larger state dimension worsens synthesis |
| Visible + action history k=8 | 0 | 9.6% | 18 timeouts |
| Visible + observation history k=2 | 1 | 70.6% | 2 timeouts |
| Visible + observation history k=4 | 1 | 33.9% | 10 timeouts |
| Informative 1800 transitions, visible only | 0/5 representative exact | 0% (UNKNOWN contradictory) | detects non-Markov contradiction when data abundant, but no latent recovery |
| Informative 1800 transitions, exposed full state | 5/5 representative exact | 100% | counter, gate, resource, mode, delay all exact |

## RALib limitation analysis (Phase18)

- Native RALib learns finite hidden-register equality behavior: padlock n=3/4/6/8 → 4/5/7/9 states; owned-resource 3 states; requires accepted counterexample CE; no automatic equivalence oracle.
- V2 hidden 20 remain 0/20 resolved by RALib: no faithful bridge from flat observations/actions to ParameterizedSymbols/output alphabet; equality/inequality theories lack arithmetic register updates/counters; explicit finite counter cap=4 exceeded 10 minutes and was terminated; hidden mode/counter observation interface not encoded. RALib's success is genuine for finite register equality, but does not transfer to V2 arithmetic/structured hidden state.

## Sub-problem decomposition

1. **Recognize observed state is not predictive/Markov:** sparse current system does not; abundant visible data yields UNKNOWN contradiction but no repair. CONFIRMED.
2. **Decide what latent state to introduce:** fixed history k features fail/time out; no latent-state hypothesis class. CONFIRMED dominant.
3. **Infer hidden state's current value from history:** bypassed by exposed-state oracle; production has no filtering/state-estimation mechanism. UNTESTED/real gap.
4. **Learn hidden state's update rules:** once exposed, discovery exact 15/20 and informative 5/5; largely solvable with current synthesis. Secondary.
5. **Compose hidden updates with visible rules:** exposed results mostly work; 5/20 remaining show rule-synthesis/search gap. Secondary.

Dominant cause of 0/20: **(1)+(2) missing predictive state representation**; (4) is largely learnable once state exposed.
