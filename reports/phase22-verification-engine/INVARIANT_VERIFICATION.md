# Invariant Verification

## Implementation (Layer 4 / Config F + BI ablation)

- `_observed_bounds`: bounds per numeric observed variable computed from real transitions + initial observations (min/max seen) with support counts implicit in evidence; explicitly **not** treated as universal physical invariants, only observed-scope constraints with applicability conditions.
- `_invariant_verification_pass`: after model exists, simulate structured sequences; if model predicts an observed numeric variable outside independently observed range, select that sequence and execute it against reality (invariant-directed falsification). If real mismatch -> refit/rollback via `_on_verification_mismatch`; if real matches, evidence expands scope. `invariant_checks`, `invariant_actions`, `invariant_violations` recorded.
- Also `_observed_bounds` reused for heuristic selection in rule verification and certificate scope metadata.
- Did not enforce universal invariants or derive conservation/permission formulas from thin air; benchmark worlds expose no invariant list (`invariants=()`).

## Results

- Historical budget500 F: invariant_checks43, invariant_violations0, relationship/rule actions same as E; F metrics identical to E in every aggregate (gen21/27, s100021, succ26/36, accuracy81.6%, coverage86.0%, hall5.15%, false-SAFE1595, CPU26.0 vs E33.2? F timing lower in main due noise/models; core results identical).
- Sealed F: checks38, violations0; F identical E except 2 timeouts vs0 (F extra reserve/checks?).
- Fresh F: checks29, violations0; F identical E (gen12/26, construction12/30, coverage64.4%, hall13.55%); timeout4 vsE1.
- Ablation BI (invariant-only) historical budget500: gen21/27, s100015, construction26/36, accuracy83.3%, coverage89.3%, hall6.70%, CPU13.6s — same core as BS/BX-esque; no extra gain over state-only; invariant pass had no violation triggers.
- Diagnostic rollout-scope monitor (observed-bounds abstention on predictions) was tested in an earlier iteration and rejected because it rejected valid long-horizon values, dropping coverage/h1000; disabled in frozen implementation. Test of deliberate corrupted bound constraints: no domain invariants available to verify independently; synthetic constraint violation would be caught only via certificate hash if applied after certification, not by observed-range invariant layer (which checks observed bounds, not arbitrary imposed constraints).

## Assessment

Layer4 is implemented as *evidence-bounded extrapolation testing*, not as an independent domain-invariant verifier. It produced **zero detected violations and no measurable benefit** on all three suites, adds minimal check cost and some timeout risk, and should not be claimed as effective. Genuine invariant verification requires externally/independently established constraints (conservation laws, permission boundaries, type/protocol invariants) absent from current benchmarks; without them, relying on model-inferred invariants would repeat the circularity problem. Future research should supply independent domain invariants per environment family or learn cross-trajectory conserved quantities validated on held-out interventions, then test falsification; until then keep this layer optional and low-cost.
