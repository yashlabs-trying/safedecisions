# Discovery Funnel (mandatory diagnostics)
## Definitions and caveat
For each hidden-scope environment (n=75) in the frozen B100 full benchmark, raw records store hypothesis family attempts/outcomes, validated latent discovery with latent-variable usage in learned rule expressions, complete80/1000 and multischedule recovery. "Representable" is an **analyst-defined structural availability proxy** based on the hypothesis/grammar library for each kind/variant (not something the learner is told): 39/75 hidden envs (counter_bonus 5, countdown 5, delayed 5, counter_gate 4/5, mod 5, rare_threshold 1/5, misleading 4/5, composed_cf 5, state_alias 5). The "correct-family template attempted" stage counts envs where a template from the mapped mechanism family appears in the learner's attempt log; it is a template/attempt proxy, not proof of semantic correctness. No benchmark ids/categories/splits enter the learner.

## Funnel counts by configuration (hidden scope, 75)
| Config | Tested hidden | Representable (analyst) | Correct-family template attempted | Consistent candidate | Validated latent used | Genuine complete80 | Strict1000 | Multischedule recovery |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 75 | 39 | 22 | 22 | 16 | 9 | 6 | 4 |
| B | 75 | 39 | 22 | 22 | 19 | 12 | 7 | 5 |
| C | 75 | 39 | 22 | 22 | 18 | 8 | 5 | 4 |
| D | 75 | 39 | 22 | 22 | 15 | 4 | 1 | 1 |
| E | 75 | 39 | 22 | 22 | 19 | 5 | 1 | 1 |
| F | 75 | 39 | 24 | 24 | 21 | 6 | 1 | 1 |
| G | 75 | 39 | 29 | 29 | 26 | 6 | 1 | 1 |
| H | 75 | 39 | 29 | 29 | 26 | 6 | 1 | 1 |
| I | 75 | 39 | 29 | 29 | 26 | 6 | 1 | 1 |
Control false latent inventions were 0/20 for every configuration. The raw file `raw/derived_summary.json` contains the same numbers in machine-readable form; per-env hypothesis family attempts/outcome logs are in `raw/sealed24_b100.json`.

## Reading of the funnel
- Representation is the first large cut: only 39/75 hidden envs are structurally supported at all; only 22–29 have a matching-family template attempted within budget. The remaining losses occur before validation has a chance: 6–8 of the representable set were never reached by the template attempt stage.
- Independent validation is not sound: A validates latent models with latent use in 33 hidden envs but only 9 are genuine complete80 (precision 27.3%); B 38→12 (31.6%); C 36→8 (22.2%); D 33→4 (12.1%); E 45→5 (11.1%); F–I 45→6 (13.3%). More validated latent lineages (E–I) actually lowered genuine precision. This is the single most important quantitative finding: **the learner generates/validates many plausible but wrong latent proxies**.
- Oracle diagnostics (separate; sample10) confirm representational exposure raises mean accuracy 47.5→80.0% and complete80 2→6/10, while extra budget raises accuracy to 60.3% and complete80 to 5/10; neither reaches the white-box ceiling. Root causes combine representation coverage, hypothesis search/selection and incomplete validation.
