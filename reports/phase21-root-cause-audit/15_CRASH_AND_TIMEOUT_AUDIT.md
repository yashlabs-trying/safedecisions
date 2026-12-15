# 15 — Crash and Timeout Audit

## 24 KeyError failures (original Phase21, all budgets/configs)

**Exact source:** `phase21/engine.py:898-907` `_fit_pool_batch` uses the `lat` tuple stored in deferred-consistent entries (`deferred_consistent` populated at `_generate_hypotheses` lines 925–958). That latent node map was computed for the node set existing at generation time. Later evidence creates new nodes; when deferred candidates are fitted at lines 1148–1151, 1166–1169, or 1198–1203, `fit_latent_candidate` indexes `lat[t.node_id]`/`lat[t.child_id]` for nodes not in the stale map, raising `KeyError: <new_node_id>`. The same stale map can also misalign evidence for existing nodes after rollback/refit. Failing families: internal modes, modular counters, interacting two-flags; **all 24 are configuration D/E**, exactly 12 each. No A/B/C failures.

| Env | Config(s) | Budgets | KeyError node id | Triggering representation notes |
|---|---|---|---|---|
| p21_mode_dev_gate | D, E | 20 | 13 | deferred mode/counter candidates; new node after first hypotheses |
| p21_mode_ho_accum | D, E | 20 | 15 | deferred mode_cycle candidates |
| p21_mode_ho_four | D, E | 20 | 13 | deferred mode_cycle candidates |
| p21_mod_ho_gate4 | D, E | 20 | 13 | deferred mode_cycle candidates |
| p21_inter_dev_flags | D, E | 50,100,250,500 | 43,49,49,49 (D); 43,53,53,53 (E) | deferred two_flags candidates after accumulating evidence |
| p21_inter_ho_flagsxor | D, E | 50,100,250,500 | 36,55,55,55 (D); 36,55,55,55 (E) | deferred two_flags candidates after accumulating evidence |

Exact repro (frozen branch):

```bash
cd /Users/harshvardhansinghshekhawat/phase21-latent
python3 -m phase21.run_experiment --ids p21_inter_dev_flags \
  --budgets 500 --configs E --splits dev --timeout 2.5 \
  --out /tmp/repro_keyerror.json --no-attempts-file
# raw record => "error": "KeyError: 53"
```

**Impact:** each failing run records an error and terminates early (e.g., 56–78 actions used vs 500 budget), preventing otherwise successful discovery. All 24 are implementation defects, not hidden-state impossibility. The diagnostic `FixedConstructor` in `phase21_audit/fixes.py` recomputes latent maps against current nodes before fitting; on all 27 deterministic hidden at budget500 with an 8 s cap it yields **E/D genuine80 22/27, strict1000 15/27** (vs 20/18 and 13/12 frozen), with only 2 timeouts (`cnt_ho_balance`, `mode_dev_router`); the two flags cases now succeed. This corrected diagnostic result is separate from frozen baseline and does not modify frozen code.

## 10 computational timeouts (2.5 s per-run wall cap)

| Env | Config(s) | Budget | Actions before cap | Consequence |
|---|---|---|---|---|
| p21_cnt_ho_balance | D, E | 250, 500 (4 runs) | 47–219 | candidate fitting/validation exceeds cap; 30 s retry completes at ~8.4–8.5 s but still fails h80=8.75% (not purely compute) |
| p21_prev_dev_repeat | D, E at250; D at500 (3) | 250/500 | 206 etc | 30 s Fixed retry completes (D, 5.4 s) and succeeds strict80+1000 (prev_action_flag) |
| p21_prev_ho_pair | E at250; D at500 (2) | 250/500 | 148 etc | 30 s retry D completes 7.3 s, strict80 yes, h1000 false |
| p21_mode_dev_router | D at500 (1) | 500 | 186 | 30 s retry completes14.45 s, still fails (mode clamp effect grammar/rollback) |

**Impact:** 10 runs prevent otherwise possible discovery; for 2 previous-action cases longer compute recovers success, for balance/mode_router the underlying algorithm/grammar still fails even after compute. D has 6 timeouts, E 4; A/B/C none. The per-run cap is part of the frozen benchmark protocol; matched for all configs.

## Sealed benchmark failures

Sealed 288 runs: **28 KeyError +9 Timeout error records** (some extra timeout placeholders; `timed_out` count 9) plus misses. Same stale-map bug disproportionately hits sealed interactions/novel compositions/delays; sealed results inherit defect and timeouts. No crashes on A/B/C; Errors only D/E (sealed KeyErrors on `mode_ho_c`, `delay_ho_d`, `inter_dev_b`, `inter_ho_c`, `comp_*`; timeouts on counter/mode/delay cases). This confirms the bug is general, not original-benchmark-specific.

## How many failures are purely implementation defects?

At budget500 original E: 2 deterministic hidden (`inter_dev_flags`, `inter_ho_flagsxor`) from KeyError; 1 timeout (`cnt_ho_balance`) plus D other timeouts. Diagnostic fix + 8 s recovers both flags and the previous-action cases (E 20→22, D18→22 completed successes; 25/27 runs completed) and strict1000 E13→15, D12→15. Of 7 E undiscovered deterministic at budget500, 2 are implementation crashes, 1 timeout/compute + logic, and 4 logic/validation/grammar (bonus, phase, mode_router, mode_accum wrong proxy). Thus implementation defects explain a material minority (~2–4 of 27 hidden; 24/1260 runs total ~1.9%) but not the dominant construction gap.
