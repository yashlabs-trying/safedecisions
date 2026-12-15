# Incremental Construction

## Implemented behaviour

Phase22 preserves Phase21's incremental core and adds a reserved post-construction verification stage (`phase22/engine22.py:Phase22Constructor.run`):

1. Construction phase uses budget `B - reserve` (reserve = 0 for B; 20% for any verification layer when total≥50) with the frozen Phase21 incremental loop:
   - initial 1–4 actions -> partial observed rules;
   - De Bruijn order-4 exploration + dirty-action-only refits;
   - contradiction/need-state detection -> compact latent hypothesis generation and candidate fitting;
   - targeted experiments + short validation + adoption/rollback;
   - only affected action rules refitted on visible conflicts; unaffected validated knowledge preserved.
2. Verification phase uses the reserved real actions (and any unused construction budget):
   - state verification (root contrast histories);
   - rule verification (fresh deeper structured sequences);
   - adaptive deep counterexample search (D/E/F; product-state BFS up to horizon32, observed max depth9 historical/15 sealed/fresh);
   - relationship verification (dependency-directed action-pair sequences);
   - invariant-directed verification (F; observed-bound extrapolation tests);
   - refit-in-place if the adopted latent hypothesis still explains new evidence; else rollback/re-hypothesize;
   - bounded loop (max 40 rounds, verification refit cap8) to terminate safely.
3. Finalization: refit adopted hyp or visible model; build uncertainty/certificate gate (E/F); metrics/trace recording.

## Conceptual milestones (actual, not guessed total complexity)

F/E log milestones in `metrics.milestones` based on the fraction of observed action interfaces with independently supported (`SURVIVED`) rules: 20/40/60/80/100% thresholds, each recording action count, supported actions, total known actions, latent adoption, and basis. These are **not** claims about total environment complexity; they reflect currently exposed action interfaces and validation scope. In results, F reached milestones only when action rules were supported; milestone records are in raw `metrics.milestones`.

## Incremental guarantee and limits

- Partial models are always built from observed actions only; no manually supplied environment-specific state/rule is provided to B–F.
- Unaffected verified action knowledge is preserved during visible refits; latent refits modify only observed rules inconsistent with new evidence.
- Verification feedback is fed back into discovery via evidence additions + refit/rollback and re-hypothesis search (e.g., boundary mismatch at `flag_dev_gate` -> refit press precondition; proxy mismatch at `mode_dev_gate` -> rollback/adopt `mode_cycle`).
- **Limits observed:** reserving 20% for verification reduces exploration on fresh mechanisms, lowering construction/hidden discovery vs B; state verification only logged conflicts late for monotonic counters (`cnt_bonus` need_state at action405) and did not lead to counter discovery; invariant layer gave 0 violations; relation layer rarely fired. Reservation should be adaptive by uncertainty/candidate disagreement rather than fixed.
