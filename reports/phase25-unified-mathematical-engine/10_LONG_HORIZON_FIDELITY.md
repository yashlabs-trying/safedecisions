# Long-Horizon Fidelity
## Protocol
Strict open-loop simulation only: no ground-truth injection, no resynchronization, no hidden-state access, no evaluation-time model correction. Group1/Group3 primary schedule 1000 steps with independent seeds; complete trajectory requires exact emitted state/acceptance/reward/termination/invariant match at every step (UNKNOWN is not completion). Additional 3×250 schedules used for multischedule mechanism recovery. 10,000-step horizons were not run in Phase25 for SafeDecisions; Spatial IR historical reproduction includes reported 10,000-decision-step 4/4 exact + 3/3 clean-learned worlds and a delayed-proxy divergence at decision step6 / parameter-change divergence step213.

## Complete trajectory counts (1000 steps; denominator 100)
| Config | Group1 historical complete1000 | Group3 fresh complete1000 | Group1 strict hidden1000 | Group3 strict hidden1000 |
|---|---:|---:|---:|---:|
| A | 22 | 14 | 7/75 | 6/60 |
| B Spatial-only | 4 | 17 | 0 | 0 |
| C | 22 | 14 | 7/75 | 6/60 |
| D | **24** | **28** | 7/75 | 6/60 |
| E hybrid | 21 | 23 | 4/75 | 1/60 |
| F residual | 21 | 23 | 4/75 | 1/60 |
| G dual | 21 | 23 | 4/75 | 1/60 |
| H/I | 21 | 22 | 4/75 (H/I17 ≥80) | 0/60 |
## Error source separation
- **Incorrect structure / missing representation:** dominant cause; strict hidden1000 remains 7/75 historical and 6/60 fresh for A/D. E hybrid solves more 80-step trajectories but loses strict1000 (4/75 historical,1/60 fresh) because newly admitted guarded/coupled models are incomplete/wrong beyond short horizons.
- **Incorrect parameters/initial conditions:** counter cap/initial extension improves representation but strict1000 only cap5/Rare etc; coupled/two-indep 80-step models fail by 1000; no systematic parameter-isolation study in Phase25.
- **Numerical integration/floating precision:** not applicable to discrete SafeDecisions exact semantics; Spatial IR reproduction uses tolerances and must remain separate, not compared as exact. No numerical divergence attribution for Python benchmark (integer/boolean states); internal expressions can overflow? no.
- **Incorrect event timing/discrete transitions:** major in FSM/queue/guarded mechanisms (not represented or proxies), plus Spatial affine model failure after first hidden-state divergence in hybrid envs.
- **Error propagation:** hidden-proxy models projected by evaluator from own wrong state, causing large long-horizon errors; dual audit shows 1 fresh +6 historical both-wrong agreeing explanations.
- **Targets:** strict hidden1000 target30% not met (historical D 9.3%, fresh D 10%); strict80 hidden historical D 16%/E24%; fresh A/D10%. No corrected/event-driven resync mode implemented (strict only). **Verdict long-horizon: NO GO / research only.**
