# Adaptive Deep Counterexample Search

## Implementation (Layer 5; configs D/E/F and BA ablation)

- Replaces fixed 4-action validation/probing with **product-state BFS** (`_bfs_distinguishing`) between:
  - competing fitted candidate models (all pairs), and
  - current model vs visible-only model when a single candidate remains;
  - fallback: structured long sequences up to horizon32 with differing signatures.
- BFS starts from each model's full initial state (including latent initial); actions from randomized interface; compares accepted + observed state + reward/termination/invariants prefix; skips already observed root histories; returns shortest fresh distinguishing sequence; state cap6000, depth capped by remaining actions/max32.
- During verification stage, sequences executed from root; real outcome added as evidence; mismatch triggers refit-in-place/rollback; candidates refit/eliminated. Horizon search effectively spans 4,6,8,11,16,24,32 (BFS naturally shortest; observed deepest found: **9 historical, 15 sealed, 15 fresh**). Metrics: adaptive_bfs_calls/visited/max_depth_found.
- BA ablation enables adaptive layer only (fast-fit base, reserve20%); full D adds state/rule/relationship + adaptive.

## Results

- **Ablation BA historical budget500:** genuine hidden discovery **22/27** (highest of all configs/ablations), construction **27/36**, accuracy **86.1%**, coverage90.7%, hall5.04%, false-SAFE1,633, CPU15.4 s. Adaptive alone is the strongest single added layer; it found the deep distinguishing sequence for `mode_dev_gate` / `mode_ho_four` etc and replaced wrong counter proxies with correct mode cycles.
- **D vs C (adding adaptive atop C) historical budget500:** genuine20→21, strict1000 19→21, construction25→26, accuracy82.3→84.4%, hall6.79→5.01%, false-SAFE2,157→1,599; fresh C→D strict1000 11→12, construction13→14, hidden11→12, accuracy64.6→65.7%; sealed C→D hidden9→11, strict1000 8→9, construction14→16, accuracy73.7→75.7%. Consistent positive but smaller than engineering-fix jump.
- Deepest found depth: 9 historical, 15 sealed/fresh, exceeding Phase21's 4-action verification limit (audit proxies shortest6–11; one 11). In fresh, some mechanisms beyond horizon15 (novel compositions/interacting) remain undetected.
- On historical, adaptive+rule/state reduces strict1000 gap from 15→21 (B→D/E/F); fixes wrong-family proxies `mode_dev_gate`, `mode_ho_four`, `mod_ho_accum5`, and boundary-effect proxies `flag_dev_gate`, `prev_ho_pair`, delay double/burst; all 7 pass80/fail1000 proxies are fixed in C/D (C s1000 19; D/E/F 21).
- **Costs:** BFS calls/states bounded; adaptive sequences consume reserved real actions; E/F fresh construction lower due reserve/abstention. Adaptive model checking is cheap CPU for small states; exact CPU15–24s suite budget500 vs frozen A high due timeouts/slow candidates.

## Limitations / failure behaviour

- BFS only finds distinctions within state cap/depth/budget; failure to find is not proof of equivalence.
- Observational equivalence under allowed horizon/budget remains possible (`flag_dev_latch` inverted flag, `cnt_dev_cap` unbounded-equivalent); these are behaviorally valid and should be treated as equivalence classes, not false detection.
- BFS compares only fitted candidate/visible models; if the correct mechanism was never generated (new sealed modes/compositions), no sequence can find it.
- Reserve of 20% construction budget reduces discovery on fresh; adaptive allocation based on candidate disagreement/uncertainty would recover budget where no disagreement exists.
- Adaptive+certificate does not fix ambiguous stochastic false-SAFE or observed-effect grammar/counter trigger.

**Verdict:** Layer5 is the most valuable **new algorithmic** verification layer; it converts deep proxy ambiguity into real distinguishing experiments and raises historical strict1000 from 15 to21 of27, with consistent smaller gains sealed/fresh. Keep and refine (adaptive budget allocation, deeper/horizon-guided search, equivalence certificates).
