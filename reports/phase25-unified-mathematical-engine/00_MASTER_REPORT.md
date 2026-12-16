# Phase 25 Master Report — Unified Symbolic and Mathematical World Discovery

## Verdict
Phase 25 integrated the actual Spatial IR mathematical discovery components (vendored unmodified from Spatial IR commit `b558f3f`) with the Phase 24 SafeDecisions discovery engine and evaluated them on three benchmark groups. **Integration produced a clear gain on continuous/mathematical observable dynamics and a modest 80-step gain on 6 previously unrepresentable hidden mechanisms, but it did not improve genuine hidden-mechanism discovery on the fresh Phase 25 suite, hurt strict 1000-step hidden success when hybrid families were enabled, and did not solve queue/FSM mechanisms.** No component produced progressive knowledge accumulation. Overall: **CONDITIONAL GO for retaining the Spatial IR difference-discovery bridge and selected hybrid representations; NO GO for production/API V1 or for claiming general unified world discovery.**

## Repository isolation and provenance
- Phase 24 starting point: `/Users/harshvardhansinghshekhawat/phase24-discovery`, commit `32f20a6` (freeze `df53f37`, fix `a882494`).
- Spatial IR: `/Users/harshvardhansinghshekhawat/spatial-ir-research`, branch `research/spatial-ir-mathematical-world-engine`, commit `b558f3f` — verified.
- New isolated worktree: `/Users/harshvardhansinghshekhawat/phase25-unified`, branch `research/phase25-unified-mathematical-world-engine`, starting from `32f20a6`. Freeze commit `4ceaa8e`; code/manifests/reports committed locally; no pushes. Production Graph IR/Rust core and original Spatial IR repo untouched. No external LLM/paid APIs; CPU-only (experiments run under the existing Spatial IR venv Python for numpy/scipy; target 16 GB; observed peak RSS ~127 MiB).

## Capability audit (see 01/02)
Spatial IR is a genuine mathematical/ODE representation and execution layer: typed expressions, units/dimensions, RK4/Verlet/core ODE, events, feature-library STLSQ/weak-form discovery, Snapshot/branching, bridge to Graph IR. However, **executing supplied equations is not automatic discovery**, and the supplied discovery pipeline is continuous-state ODE/difference sparse regression on observed variables, with no automatic discrete hidden-state/FSM/guarded-transition induction. On Phase 24's 36 unrepresentable discrete hidden environments, Spatial IR as supplied can represent **0/36** full mechanisms (it can model numeric components but lacks hidden discrete state, boolean guards, modular/FSM, queues). Hybrid representation/parameter extension adds **26/36** representable mechanisms (total **65/75=86.7%** of hidden historical environments). Remaining 10 are arbitrary hidden FSMs (5) and queue/retry mechanisms (5).

## Primary experiment — 36 missing historical environments (Group 1, Phase24 benchmark, budget 100)
Exact 36 IDs and per-environment matrix are in `raw/missing36_matrix.json` and report `05_36_MISSING_ENVIRONMENTS.md`.

| Config | Missing-36 structural-match ≥80 | Missing-36 genuine ≥80 (any proxy) | Missing-36 strict1000 | Full hidden genuine ≥80 |
|---|---:|---:|---:|---:|
| A Phase24 B baseline | 2 | 2 | 1 | 12/75 |
| B Spatial IR standalone | 0 | 0 | 0 | 0/75 |
| C representation only | 2 | 2 | 1 | 12/75 |
| D C + Spatial discovery | 2 | 2 | 1 | 12/75 |
| E D + hybrid families | **7** | **8** | 1 | **18/75** |
| F E + residual | 7 | 8 | 1 | 18/75 |
| G F + dual verification | 7 | 8 | 1 | 18/75 |
| H/I G + math memory/transfer protection | 7 | 8 | 1 | 17/75 |

Hybrid representation expansion increased genuine 80-step discoveries on the missing 36 from 2→8 (+6; e.g., 4 `coupled_counters` via `counter_pair_coupled`, 1 `two_indep` via `counter_pair_independent`; one queue proxy is not structural). It did **not** improve strict1000 on the missing set (1/36 remains the cap-5 counter gate; coupled/two-indep successes fail after 80 steps). Across all 75 hidden environments, E raises genuine ≥80 from 12→18 (16%→24%), but strict1000 drops from 7→4 because synthesis/hybrid overhead loses 3 long-horizon successes on previously representable environments; one timeout occurs. D is the best balanced combined config for historical tasks (same hidden strict as baseline with improved complete1000/accuracy).

## Full historical Phase24 suite results (Group 1, 100 envs × configs A–I, budget 100, 900 runs, 145 s)
| Config | Hidden ≥80 | Strict1000 | Construction/100 | Complete1000/100 | Acc % | Cov % | Hall % | False-SAFE | Spatial models | Timeouts/errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 12/75 | 7/75 | 38/100 | 22/100 | 63.47 | 88.67 | 28.42 | 21174 | 0 | 0/0 |
| B | 0/75 | 0/75 | 5/100 | 4/100 | 10.77 | 11 | 2.09 | 138 | 11 | 0/0 |
| C | 12/75 | 7/75 | 38/100 | 22/100 | 62.9 | 87.62 | 28.21 | 20724 | 0 | 0/0 |
| D | 12/75 | 7/75 | 38/100 | 24/100 | 64.62 | 87.62 | 26.25 | 19005 | 11 | 0/0 |
| E | 18/75 | 4/75 | 44/100 | 21/100 | 65.76 | 91.37 | 28.04 | 21421 | 11 | 1/1 |
| F | 18/75 | 4/75 | 44/100 | 21/100 | 65.76 | 91.37 | 28.04 | 21421 | 11 | 1/1 |
| G | 18/75 | 4/75 | 44/100 | 21/100 | 65.83 | 91.37 | 27.95 | 21363 | 11 | 1/1 |
| H | 17/75 | 4/75 | 43/100 | 21/100 | 62.45 | 77.37 | 19.3 | 13044 | 11 | 1/1 |
| I | 17/75 | 4/75 | 43/100 | 21/100 | 62.45 | 77.37 | 19.3 | 13044 | 11 | 1/1 |

## Fresh sealed Phase25 suite (Group 3, 100 new envs: 25 discrete, 25 math-dynamic, 25 hybrid, 15 interacting hidden, 10 ambiguous/unsupported; budget 100, 900 runs, 580 s)
| Config | Hidden ≥80 | Strict1000 | Construction/100 | Complete1000/100 | Acc % | Cov % | Hall % | False-SAFE | Spatial models | Timeouts/errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 6/60 | 6/60 | 23/100 | 14/100 | 42.56 | 70.3 | 39.45 | 23074 | 0 | 13/13 |
| B | 0/60 | 0/60 | 20/100 | 17/100 | 20.84 | 21 | 0.77 | 79 | 21 | 10/10 |
| C | 6/60 | 6/60 | 23/100 | 14/100 | 42.87 | 70.63 | 39.31 | 23091 | 0 | 13/13 |
| D | 6/60 | 6/60 | 37/100 | 28/100 | 49.8 | 70.62 | 29.48 | 16156 | 21 | 13/13 |
| E | 6/60 | 1/60 | 37/100 | 23/100 | 48.05 | 75.7 | 36.52 | 21538 | 21 | 14/14 |
| F | 6/60 | 1/60 | 37/100 | 23/100 | 48.05 | 75.7 | 36.52 | 21538 | 21 | 14/14 |
| G | 6/60 | 1/60 | 37/100 | 23/100 | 48.05 | 75.7 | 36.52 | 21538 | 21 | 14/14 |
| H | 5/60 | 0/60 | 36/100 | 22/100 | 44.08 | 62.7 | 29.69 | 15092 | 21 | 14/14 |
| I | 5/60 | 0/60 | 36/100 | 22/100 | 44.08 | 62.7 | 29.69 | 15092 | 21 | 14/14 |
- **Spatial IR standalone B** solves 15/25 observable affine mathematical-dynamic environments (~100% exact strict predictions on those) with 0 hidden-state discoveries and very low coverage (21%); its visible difference models are accepted on 21 envs, and it refuses/fails elsewhere. It produces 0 silent-wrong on accepted predictions (hallucination 0.77%) at low coverage.
- **D** (Spatial difference discovery added to baseline) raises construction 23→37/100 (+14), complete1000 14→28 (+14), accuracy 42.56→49.80% (+7.24 pp), and lowers hallucination 39.46→29.48% at essentially equal coverage (70.30→70.62%). All +14 construction gains are the mathematical-dynamic category (1→15/25); hidden discovery stays 6/60.
- **E hybrid** reshuffles hidden successes (hybrid category 3→5, discrete 0→1, interacting 3→0), leaves total 6/60 but drops strict1000 6→1 and raises timeouts13→14 and hallucination36.5%. F residual analysis flags structured residuals in 45/100 envs but yields no metric gain over E. G dual-engine logs 75 disagreements across 21 dual-model envs, 14 spatial-correct/symbolic-wrong, 6 both-correct, 1 both-wrong/agreeing; no performance gain or reliable warning action. H/I lower coverage to62.7% and hallucination to29.7% but strict1000 drops6→0.
- Timeouts: 13/100 for A/C/D, 10/100 B, 14/100 E–I, concentrated in math_affine2 (10/25) and unsupported_irregular (3–4/5) — satisfies neither crashes=0 target nor reliability. Root causes include baseline exploration/hypothesis cost on complex/nonterminating finite-state mechanisms and process-level timeout.

## Other experimental results
- **Spatial IR reproduction (Group 2):** actual vendored code at budgets100/1000 reproduces 24/36 and 27/36 discovered-within-tolerance; at B1000: 27 discovered, 6 correct refusals, 3 unexpected-accurate observational equivalents, 0 wrong-supported/silent-wrong/false-refusal. Hidden-state module: state-conflict detected for latent-force and hidden-velocity; hidden velocity recovered; mass parameter identified; latent-force parameters/temperature/discrete mode not solved. These are synthetic continuous Level-C tasks, not comparable to discrete Phase24 budgets.
- **Mathematical adapter transfer (dedicated direct experiment):** support structures are written/retrieved/challenged/adapted/promoted/revoked in persistent memory; on 20 heldout envs at checkpoints 0/10/25/50/100 cold and memory both succeed 15/15 affine and 0/5 changed-semantics; math memory uses prior support on 15/20 and reduces mean fit time ~1.6→1.4 ms (~10–12%, not 2×); adversarial revokes all 5 misleading changed-semantics priors. No success/observation improvement; knowledge accumulation unproven.
- **Observation efficiency (staged 10-env subset, 7 budgets 10–1000, 350 runs, 136 s):** at budget25 Spatial B solves 3/10 (all math-dynamic) vs A 1/10; D accuracy58.2% vs A39.4%; at high budgets B/D suffer timeouts. No robust 2×/5× observation reduction established.
- **Oracle diagnostics (separate, 6 failed missing-36 envs):** additional budget500 raises mean accuracy20.3→54.1% and solves 3/6 strict; full-state observation raises mean accuracy84.7% and complete80 to5/6 (latent strict metric N/A because full state is observed), but coupled counters remain only 12.9% accurate even with full state—structure synthesis/validation remains limiting. Exact reference ceiling100% by definition. Role-guided experiment oracle and separate dependency/structure/parameter-only interventions were not implemented; see `16`/`17` report notes.
- **Targets (fresh sealed25, config D is balanced best; E for 80-step hidden):** representation coverage historical 65/75 (86.7% ≥80% target; fresh structural representability analyst count ~33/60 hidden=55%); hidden-state discovery fresh 6/60=10% (target40%, fail; historical E18/75=24% still fail); unfamiliar construction fresh37/100=37% (target60%, fail; historical E44/100=44%, fail); strict hidden1000 fresh6/60=10% (target30%, fail; historical D7/75=9.3%, fail); silent hallucination fresh29.5% D (target<10%, fail; historical26.3% fail); useful coverage70–71% D (target85%, fail); validated-model precision below80% (fail); crashes/timeouts: 13–14/100 fresh and 1/100 historical E+ (fail); observation reduction2× and negative-transfer detection90% unproven.

## Final integration decision
**CONDITIONAL GO** to permanently keep the *minimal Spatial IR difference-discovery/representation bridge* for observable continuous/affine mathematical components (large, reproducible gain on math-dynamic tasks: +14/25 construction and −10 pp hallucination on fresh sealed25 at matched budget; exact strict 1000-step success on 15/25 observable math dynamics). **CONDITIONAL GO for research** on hybrid guarded/coupled counter families (they add 80-step missing-environment recovery +6/36 but currently hurt strict1000). **NO GO** for production, API V1, general hidden-state discovery, queue/FSM unification, or knowledge-accumulation claims. Full verdicts, answers to the 22 final questions and comparison table are in `22_FINAL_INTEGRATION_VERDICT.md`.
