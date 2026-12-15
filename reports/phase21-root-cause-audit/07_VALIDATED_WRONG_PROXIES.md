# 07 — Validated Wrong Proxies and Temporary-Correct Explanations

## Exact intersection: discovery vs 1000-step completion

Original Phase21 benchmark, E budget 500:
- **20** genuine hidden discoveries at strict 80 steps (out of 27 deterministic hidden).
- **13** of those complete strict 1000 steps.
- **7** pass at 80 but fail by 1000: `flag_dev_gate`, `prev_ho_pair`, `mode_dev_gate`, `mode_ho_four`, `delay_dev_double`, `delay_ho_burst`, `mod_ho_accum5`.
- Additionally `mode_ho_accum` is **not** a genuine80 discovery (h80 91.25%) but `validated_latent_discovery=true` with wrong `counter_inc_reset` proxy; and `mod_ho_gate4` passes 1000-step schedule yet is not globally equivalent (shortest distinguishing sequence length **11**, `advance×10, unlock`), exposing a held-out-schedule aliasing blind spot.
- Some "successes" are **behaviorally equivalent representations**, not the original hidden variables: `flag_dev_latch` (inverted previous-action flag with initial True), `flag_ho_guard` (inverted toggle flag init False), `cnt_dev_cap` (unbounded counter is observationally equivalent when only threshold ≥2 and reset matter), `mod_ho_gate4` only equivalent up to tested horizon.
- D at budget500 has 18 genuine80, 12 strict1000, 6 pass80/fail1000 (`flag_dev_gate`, `mode_dev_gate`, `mode_ho_four`, `delay_dev_double`, `delay_ho_burst`, `mod_ho_accum5`); E additionally has `prev_ho_pair`.

## Validated wrong proxies: shortest distinguishing sequence audit

BFS from initial over pairs `(learned model state, true environment full state)`, comparing accepted + observed next state (+reward/term/invariants), limiting to shortest sequences up to depth8/14. Raw: `raw/proxy_audit.json`, `raw/all_success_proxy_classification.json`.

| Env (E B500) | Selected latent/rule issue | Latent family vs true | Shortest distinguishing sequence (roles) | Len | In Phase21 probe cache (max4)? | Why proxy passed validation |
|---|---|---|---|---:|---|---|
| flag_dev_gate | correct latent `bool_toggle_reset`, but observed press precondition `h0` lacks `v0 < 5` cap | correct family | pulse, press×6 | **7** | No | Validation/probes max4 actions; x reaches cap5 only after 5 accepted presses (total7 with pulse), boundary never sampled |
| prev_ho_pair | correct `prev_action_flag`; learned `use` effect decision tree on v0 values | correct family | prime, use, prime, use, use, use | **6** | No | Effect overfit observed v0 values; boundary values beyond training reached only after 6 actions |
| mode_dev_gate | `counter_inc_reset` proxy vs true mode cycle K3 | wrong family | turn×7, act | **8** | No | Counter precondition learned `h==1||h==4`; diverges at h=7 (mode 1); short probes fit |
| mode_ho_four | counter proxy vs true mode cycle K4 | wrong family | cycle×6, pulse | **7** | No | Learned counter pre `h>1 && h<=3`; divergence at h=6 (mode 2); probes max4 |
| delay_dev_double | `delay_timer` D3 update correct; learned `v0` effect overfit | correct latent | arm,wait×3,arm,wait×3 | **8** | No | Only first burst observed/validation; second burst cumulative v=2 vs learned clamp1 |
| delay_ho_burst | same | correct latent | charge,tick×3,charge,tick×3 | **8** | No | same |
| mod_ho_accum5 | counter proxy vs true mode cycle K5 | wrong family | dump,tick×5 | **6** | No | Learned tick precondition/effect overfit visited values; divergence on accumulated counter |
| mode_ho_accum (validated, fails80) | counter proxy vs true mode cycle K3 | wrong family | (not in proxy list, h80 fail) | — | — | Selected wrong family; h80 91.25 / h1000 96.4 |
| mod_ho_gate4 (passes 1000!) | counter proxy vs true mod4 gate; learned pre `h==2||h==6` | wrong family | advance×10, unlock | **11** | No | Held-out schedule reached check only at matching residues; shorter/certain schedule misses |

### Distinction metrics

- **Minimum counterexample length:** 6–8 actions for all seven 80-pass/1000-fail proxies; 11 for the `mod_ho_gate4` aliasing case. **None is in the frozen generic probe cache (lengths 1–4 only).**
- **Observations required:** if one knew the action pattern, 6–8 further real actions from initial; no existing sequence in `observed_histories` or `executed_sequences` reaches them in root history. (They appear only as substrings inside continuous De Bruijn trajectories with different prior hidden states/histories, so validation from root omits them.)
- **Competing hypotheses:** candidate pool starts with up to 4 fitted consistent hypotheses; oracle candidate insertion (Experiment C) includes correct candidate but selected wrong proxy on `flag_dev_gate`/`prev_ho_pair` etc. because dynamic validation does not generate distinguishing sequences; number of candidates not the blocker—the distinguishing experiment is.
- **Time/actions needed to distinguish:** 6–8 targeted actions; at max4 per experiment current cache has no such sequence; one could compose/append two probes (e.g., two bursts) but `_probe_sequences` doesn't; validation suite also uses the same ≤4 cache. Within budget (≤500), one 6–8 action experiment would distinguish easily if generated.
- **Could existing active experimentation have discovered it?** No, because candidate experiment selection (`_choose_sequence`) searches only `self.sequence_cache = _probe_sequences(max_len=4)` (plus a first unexecuted short sequence). No experiment of length6–11 is ever proposed. Even with more budget, same cache bounded length prevents it; this is an algorithmic horizon/experiment-generation gap, not data starvation.

## Why they are temporarily correct

All proxies agree on the short histories the learner sees and on the 80-step held-out trajectory; they diverge only after:
- cumulative repeated actions cross a cap/boundary (`flag_dev_gate`),
- a second delayed burst resets/increments visible value (`delay_double/burst`),
- modular counter wraps past visited residues (`mode_gate/four/accum/gate4`),
- a previous-action effect is applied to values outside training range (`prev_ho_pair`).
They are not identical short-horizon mechanisms: each has a concrete shortest counterexample, but the frozen experiment generator cannot produce that counterexample. This is the central reason validated latent explanations are only temporarily correct.
