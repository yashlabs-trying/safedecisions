# RALib Hidden-State Results

| Target | Method | Result | Notes |
|---|---|---|---|
| V2 hidden latent-state 20/20 baseline failures | RALib direct bridge | **0/20 resolved (BLOCKED/FAILED)** | No faithful data abstraction/output alphabet bridge; arithmetic register theories unavailable; not counted as success |
| Hidden register padlock (native RALib harness) | SLλ with one CE | 3 digits: 4 states/6 trans; 4:5/8; 6:7/12; 8:9/16; 8-digit time 1.01s, 293.6MB JVM | genuine hidden-register equality behavior learned from queries |
| Hidden resource ownership (native) | SLλ with one CE | 3 states/4 transitions, 2.2ms | finite ownership register learned |
| Explicit finite hidden counter (native attempt) | SLλ | cap=4 exceeded 10 minutes without output; terminated | explicit-state explosion/learning blow-up; no arithmetic register update |
| V2 strict 80-step improvement | direct integration | **NOT TESTED** (bridge blocked); no claim | Would require bridge + Graph IR translation |

Conclusion: RALib's actual upstream register-automata machinery demonstrably solves finite hidden-register/equality behaviors, but our independent V2 hidden failures are not resolved by the upstream algorithm within available representations. It does not provide arithmetic hidden-counter learning or a drop-in SafeDecisions bridge.
