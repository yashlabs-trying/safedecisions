# Acquisition and stopping

The new adapter starts with 17 possible upper limits from 0 to 16. For each available revision, count the limits that would accept a unit patch. If k of N survive a positive answer, a uniform prior yields expected elimination 2k(N−k)/N. The rank uses k(N−k) divided by estimated cost. Ties prefer earlier candidates. The experiment used unit costs within each snapshot, so heterogeneous cost ranking is unevaluated. The query localizes uncertainty to the precondition at that revision. The increment, termination behavior, rejection effect and bounded state space are adapter assumptions.

Stop on exhausted budget, empty family, zero discrimination, cancellation or invalid snapshot. Only actual support permits a verified answer. A zero information score inside the model cannot establish truth outside the model. Demand mode instead examines only prefixes on the selected paths. It stops each path on rejection, so even longer options reuse the rejected prefix. It makes no claim of global optimality over unlisted alternatives.

| Arm | Discovery calls | Total calls | First exact / 546 | Discovery and setup ms |
|---|---:|---:|---:|---:|
| Repaired Phase 12 |304|850|516|1,960.93|
| Full |168|458|521|840.64|
| Unranked |380|490|525|2,461.73|
| No information stop |550|589|485|see raw summary|
| On demand |0|423|428|1.35|

The ranked learner used 55.8% fewer discovery probes than scanning from zero, sacrificing four first successes. It used 44.7% fewer discovery probes than Phase 12. The broader Phase 12 rule family makes this comparison sensitive to prior knowledge. The on-demand variant is preferable when only supported outcomes matter. Keep active acquisition optional for first forecasts. No neural proposals entered the engine. Phase 12's archived hybrid matched symbolic accuracy for 313 calls with extra inference. Superiority on the new distribution was not tested.

[Source](../../experimental/phase13/engine.py) · [mechanisms and references](RESEARCH.md) · [measurements](raw/summary.json)
