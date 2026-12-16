# Long-Horizon Fidelity
Strict open-loop 1000-step evaluation (no resync/hidden injection/oracle after start) on frozen results; horizons measured 10/40/70/80/100/250/1000.

Budget500 complete trajectory counts / env:
| Suite | A | C | D | F | H | I |
|---|---:|---:|---:|---:|---:|---:|
| Historical36, complete80 | 26 | 25 | 29 | 27 | 25 | 24 |
| Historical36, complete1000 | 15 | 20 | 22 | 20 | 18 | 18 |
| Phase22 sealed32, complete80 | 17 | 18 | 22 | 19 | 19 | 18 |
| Phase22 sealed32, complete1000 | 9 | 13 | 15 | 12 | 12 | 11 |
| Phase22 fresh30, complete80 | 16 | 17 | 18 | 17 | 17 | 18 |
| Phase22 fresh30, complete1000 | 12 | 15 | 15 | 14 | 14 | 15 |
| Phase23 sealed23, complete80 | 14 | 14 | 15 | 15 | 15 | 15 |
| Phase23 sealed23, complete1000 | 14 | 14 | 15 | 15 | 15 | 15 |

- Historical/sealed regression improved strongly by continuous verification/proactive D (strict1000 hidden historical22/27 vs frozen Phase22 13/27; Phase22 fresh15/26 vs12; Phase23 new sealed held-out D2/10 hidden vs A3/10).
- Accuracy at1000: historical D87.7% (A85.6), Phase22-sealed82.5% (A78.2), Phase22-fresh72.3% (A70.3), Phase23-sealed76.1% (A66.7); coverage90.7/87.1/81.0/85.5; hall4.25/5.22/10.72/11.0%; false-SAFE1401/1455/2605/2258. Strict80 target75%/complete1000 target60% not met on fresh new/Phase22 fresh (D hidden strict100015/26=57.7%, construction18/30=60%).
- Evaluation modes B/C (event/periodic correction) were NOT implemented/tested in frozen Phase23; only strict open-loop mode A measured. Corrected simulation must not be reported as open-loop. Undetectable divergence remains internally consistent wrong rules; exact reference/execution sound (Phase19/22) so failures are model, not numerical propagation.
