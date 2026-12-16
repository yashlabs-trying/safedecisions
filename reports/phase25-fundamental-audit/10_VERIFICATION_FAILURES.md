# Verification and Truth-Maintenance Failures
## Verification layers present vs what they actually check
- Evidence consistency/fit: every candidate must fit all observed transitions (`fit_latent_candidate_fast`/`fit_latent_candidate24` checks augmented evidence), preconditions via boolean expression synthesis. **Circularity:** candidate and validator both use same finite observed transitions/history tree; validation sequences generated from same action pool and candidate/visible models; no reachable-state/formal semantics check.
- Continuous rule verification + adaptive BFS (`phase22/phase23`) and Phase25 active falsification (`_validate_candidate` extra sequences): validate on finite fresh real action sequences (typically2–4 short sequences, budget-limited); does not cover all reachable hidden-state transitions/parameters.
- Certificates/ledger (H/I): content hash + scope metadata + expiry/stale check; **does not verify semantic correctness**. Evidence: in config I, **all false approvals had certificate_valid=True** (historical38/38; fresh27/27); I fresh hidden strict1000=0 with27 validated-latent-used models, all certified.
- Uncertainty/abstention (H/I): heuristic unresolved/certificate reasons; lowers coverage/hallucination but not false approvals among emitted/validated; no confidence calibration.
- Memory promotion/challenge: revalidation against observed evidence, not independent truth; supports direct math memory revocation/rejection, but engine memory skipped on timeouts and main benchmark blank.

## Quantitative failure audit (`audit_failures.py`)
Definition false approval here: hidden env, validated_latent_discovery True and latent used, but not strict1000_genuine (complete80 validated proxy that fails long horizon; some may be behaviorally equivalent/nevertrue structure). 
| Suite/config | Hidden n | Validated latent used | Strict1000 genuine | False approvals | False % of validated | Certificate-valid false approvals | Median first-failure step (validated false) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Historical A | 75 | 38 | 7 | 31 | 81.6% | 0 | 16 |
| Historical D | 75 | 35 | 7 | 28 | 80.0% | 0 | 20 |
| Historical E | 75 | 42 | 4 | 38 | 90.5% | 0 | 29 |
| Historical I | 75 | 42 | 4 | 38 | 90.5% | **38** | 19 |
| Fresh D | 60 | 21 | 6 | 15 | 71.4% | 0 | 16 |
| Fresh E | 60 | 27 | 1 | 26 | 96.3% | 0 | 23 |
| Fresh I | 60 | 27 | 0 | 27 | 100.0% | **27** | 8 |

- **Earliest point error could reasonably be detected:** for false approvals in fresh D, first actual divergence happens at step8–53 (median16); validation sequences are short (often≤4–16 actions) and may not reach the unexercised state; a longer/collision-targeted validation sequence could detect many (audit suffix lengths1–4 but need right prefix history). We did not have per-validation-sequence traces in frozen raw to classify each individual false approval; environment-level earliest detection is bounded by first emitted divergence step and by availability of a distinguishing suffix—most proxies would be detectable with targeted reachable-state validation, not with zero extra evidence.
- **What evidence is required to become trusted:** current acceptance = fits all observed transitions + passes a few fresh sequences. This is insufficient. Evidence needed: independent targeted experiments hitting collision histories and distinguishing suffixes/reachable boundary states, formal/empirical out-of-sample multi-schedule validation beyond training, proof/certificate over all reachable states for bounded models, and confidence calibration; none currently exists. Invalid invariants/dependencies: dependency fields in ledger are empty/unused for propagation; relationship/invariant layers gave no gain; certificates don't attest empirical validity.
- **Safest current operating point:** H/I certificates lower hallucination by reducing coverage, but still accept many wrong models; no layer known to guarantee safe trusted mechanism. Verification architecture cannot currently prevent silent divergence; it provides integrity bookkeeping, not truth.
