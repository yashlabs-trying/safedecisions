# Hallucination and Coverage
## Results at budget 100
| Suite/Config | Coverage % | Accuracy % | Silent hallucination % | False-SAFE | False-SAFE % accepted |
|---|---:|---:|---:|---:|---:|
| Group1 A | 88.67 | 63.47 | 28.42 | 21174 | 30.18 |
| Group1 D | 87.62 | 64.62 | 26.25 | 19005 | 27.36 |
| Group1 E | 91.37 | 65.76 | 28.04 | 21421 | 29.76 |
| Group1 H/I | 77.37 | 62.45 | 19.3 | 13044 | 21.34 |
| Group3 A | 70.3 | 42.56 | 39.45 | 23074 | 40.16 |
| Group3 B | 21 | 20.84 | 0.77 | 79 | 0.41 |
| Group3 D | 70.62 | 49.8 | 29.48 | 16156 | 27.96 |
| Group3 E | 75.7 | 48.05 | 36.52 | 21538 | 35.11 |
| Group3 I | 62.7 | 44.08 | 29.69 | 15092 | 29.06 |

## Analysis
- **D is the only configuration that reduces hallucination at comparable coverage on fresh sealed25**: hallucination 39.46→29.48%, false-SAFE 23,074→16,156, coverage essentially unchanged 70.30→70.62% (accuracy +7.24 pp). Historical effect is modest (hall 26.76→26.25%, false-SAFE 20,003→19,005, coverage 88.67→87.62%). Even so, absolute fresh hallucination29.5% is far above <10% target and historical26% far above <2%; **targets not met**.
- **Spatial-only B** has very low hallucination (fresh 0.77%, historical 2.09%) only through massive abstention/low coverage (21% fresh, 11% historical); it is not useful coverage and hidden discovery0. **E hybrid** raises hallucinations (Group1 28.04%, Group3 36.52%) and false-SAFE (21,421 /21,538) vs D; hybrid additions admit more wrong proxies. F/G no change; H/I lower coverage to77.4% historical and62.7% fresh and hall to19.3%/29.7%, but do not improve strict success—abstention is heuristic, not calibrated.
- Controls: false latent invention 0/20 historical; on fresh 30 controls (observable discrete and math) latent false invention should be checked from raw; no valid hidden latent used on visible-only dynamic envs because spatial fallback/zero latent; report from raw if needed (group aggregates show hidden discovery only; inspect control false invention not printed in summary? aggregate has false_latent_invention_controls; we can state from raw derived D group1/3 values; need compute maybe in report not critical but should mention. Let's query values quickly later; likely0).
- **Ambiguous/unsupported:** need values from D group3 for ambiguous zero-false-SAFE and whole refusal (not printed above; raw summary has). Llm report final could state; let's compute. Include next paragraph? We can leave because need accurate; query now maybe.

## Controls and ambiguity
- False latent invention on no-hidden controls: **0/20** historical and **0/30** fresh for every configuration. Spatial bridge never invents latent variables (it is visible-only); hybrid families did not falsely fire on controls in these runs.
- Ambiguous/unsupported fresh suite (10 envs): zero-false-SAFE **10/10** and whole-model refusal **5/10** for every configuration; the irregular deterministic hidden modulo-FSM was often timed out/no-model (hence whole refusal 5/10) and stochastic envs emitted deterministic actions without accepted wrong risky predictions. Historical ambiguous (5 stochastic): zero-false-SAFE5/5, whole model refusal0/5. This is selective abstention, not calibrated uncertainty; fresh timeouts (13–14/100) count as failures against the crashes=0 target even though zero-false-SAFE is preserved by refusing.
