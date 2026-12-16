# Mandatory Controlled Oracle Interventions
## Design
Six failed fresh hidden environments (one per kind: FSM, flag_counter, permissions, coupled_counters, queue_retry, two_indep) were evaluated in an isolated oracle harness (`phase25_audit/audit_oracle.py`; raw `raw/oracle_interventions.json`). Baseline config D budget100 timeout2.5; all interventions diagnostic only, never included in autonomous scores. Results mean over6 (complete/strict counts out of6):
| Intervention | Mean accuracy % | Mean hallucination % | Complete80 | Strict1000 genuine | Notes |
|---|---:|---:|---:|---:|---|
| A Original D/B100 | 21.6 | 64.9 | 1/6 | 0/6 | base |
| J Additional observations (D/B500) | 38.2 | 48.1 | 2/6 | 1/6 | permissions solved strict; others unchanged |
| B/C/D/E Full-state observation oracle (hidden count/type/initial + dependency visibility jointly; D/E B100) | 71.7 | 28.3 | 2/6 | 0/6 | FSM/permissions/flag/queue ~99–100% accuracy; coupled only41.7% |
| F + explicit grammar/hybrid E full-state | 71.7 | 28.3 | 2/6 | 0/6 | identical to D full-state; no extra grammar gain |
| K Additional search computation (timeout20, same data D/B100) | 21.6 | 64.9 | 1/6 | 0/6 | no change |
| G/H Separate structure/parameters supplied | — | — | — | — | NOT separately implemented; full-state+grammar joint above; no fabricated numbers |
| I Informative experimental sequence | — | — | — | — | UNPROVEN/not implemented for Phase25; Phase24 oracle role-guided sequences showed no robust gain (C/E mean acc37.6/46.7 vs base47.5) |
| L Correct reusable mechanism | — | — | — | — | N/A for these hidden envs (no correct library adapter); direct math-adapter manual-correct support: affine15/15 cold=manual, no success gain |
| M Correct model selection (oracle) | — | — | dual subset20/21 vs symbolic6/21 | — | separate fresh dual-model subset: choosing better of symbolic/spatial using truth gives complete80 20/21 (gain+14); oracle upper bound only |
| N Exact complete reference mechanism | 100.0 | 0.0 | 6/6 | 6/6 | white-box true world by definition, not autonomous |

## Interpretation
- Removing hidden-state representation limitation (joint count/type/initial/dependencies) is the largest single diagnostic gain: mean accuracy +50.1pp, complete80 +1/6; FSM/permissions/flag/queue reach ≈100% when true state is observed. **But** coupled counters still only41.7% accuracy even with full state—structure/update synthesis and conditional math remains a separate bottleneck; and complete80 gains are limited because full-state visible rules still need correct synthesis/generalization.
- Adding observations (5×) helps one mechanism (permissions strict1000) and raises accuracy modestly; not a general fix. Additional search/timeout has zero effect. Grammar/hybrid config E gives no benefit over D when full state is exposed. Model-selection oracle on dual-model subset would recover many environments (20/21 vs6/21 symbolic); selection/validation is a major lever independent of state representation.
- **Highest-impact missing capability among tested interventions:** (1) correct hidden-state representation/exposure raises accuracy dramatically; (2) correct model selection among existing candidates would fix up to14/21 dual-model cases; (3) more data helps selectively; (4) more compute alone does not. Oracle upper bounds not automatically achievable; they identify where research/engineering should focus. Unimplemented interventions (G/H separate parameters/structure, I sequence, L adapter for these envs) are marked N/A/UNPROVEN, not interpreted as success.
