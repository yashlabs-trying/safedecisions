# Rule Verification

## Implementation

- `rule` flag: `_rule_verification_pass`, `_select_rule_verification_sequences`, `_run_real_sequence_check`, `_on_verification_mismatch`.
- During construction phase, frozen Phase21 short validation remains (not our deeper validation).
- After construction (verification phase), up to 2 fresh sequences selected from a generic structured pool (repeats, threshold patterns, periodic cycles, cumulative bursts, length up to32), scored by model-predicted extrapolation beyond observed numeric bounds, signature diversity and length.
- Execution is strict open-loop model prediction from initial/full model state vs real observations from root; all transitions added as evidence. On mismatch: if latent adopted, first try refitting the same latent hypothesis on all evidence in place (up to8 refits); if fit fails, rollback and re-search; visible model mismatches refit dirty affected actions. Rule ID/version/certification remain auditable.
- Limits: rule verification actions ~1,888–2,448 per suite at budget500 across 36/32/30 envs; failure counts 205–305 historical/sealed/fresh; rollbacks/refits bounded.

## Results and layer contribution

- **Historical budget500:** A18/27 genuine80, strict1000 12/27; B21/15; C20/19; D21/21; E/F21/21. Rule verification (plus state+relationship in C) raises strict1000 to19 vs B15 and fixes:
  - `p21_flag_dev_gate`: B h1000 99.0% (fail) from press precondition missing `v0<5`; C-F h1000 100% (refit adds boundary rule).
  - `p21_prev_ho_pair`: B h1000 96.3% (fail); C-F h1000 100% (use-effect overfit refit).
  - `p21_mode_dev_gate`/`mode_ho_four`: wrong counter proxy selected in B; C/D/E/F replace with correct `mode_cycle` (via adaptive/rule verification); h1000 100%.
- Rule verification **alone (ablation BR)** historical budget500: gen20, strict1000 19, construction25, accuracy82.3%, hall6.79%, CPU15.4 s (fast-fit baseline); clear long-horizon improvement over B/BS/BA? BR s100019 > BS15, BA16; strong.
- **Sealed/fresh:** C/D/E/F generally did not surpass B on construction because verification reserve reduces construction budget; strict1000 fresh B12/26 vs C11/D12/E12/F12; sealed B9/C8/D9/E9/F9. Rule verification did not solve unseen mechanism/grammar/trigger failures.
- **Refit-in-place** was essential: naive rollback loops repeatedly re-adopted/rolled back (earlier iteration had 10+ verification rollbacks, high CPU); final bounded refit reduced historical verification rollbacks, still 208–372 across suite budget500 runs.

## Findings

Rule verification genuinely detects and fixes boundary/threshold/value-effect overfit under correct latent families, and this converts 80-step discoveries into 1000-step persistence. It does **not** fix:
- wrong latent family proxies when the correct hypothesis is absent/deferred (adaptive search needed);
- observable-effect grammar/coverage limits (`cnt_dev_bonus`, `cnt_ho_phase`: thresholded effects still not synthesized even after refit);
- stochastic ambiguity (no deterministic rule fits; reference emits partial predictions);
- reservation cost on fresh unseen mechanisms.

**Failure behaviour:** if no fresh structured sequence fits remaining budget or no model exists, pass returns False and verification stage exits safely; errors are recorded, not silently ignored. Certificate mutation after certification is not caught by rule verification but by Layer7.
