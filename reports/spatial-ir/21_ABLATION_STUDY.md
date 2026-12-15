# Ablation Study

Matched tasks where possible; measured raw artifacts referenced. Components that added complexity without demonstrated benefit are flagged for removal/isolation.

| Config | Description | Measured evidence | Verdict |
|---|---|---|---|
| A | Native headless physics backend only | Rapier bounce 3.92M steps/s median, RSS 2.8 MB; MuJoCo native pendulum; no canonical IR/validation | Fastest execution, no representation/discovery/consistency |
| B | A + Spatial IR + Rapier compiler | 19/19 Rapier scenarios; snapshot/restore 1.5 µs/3.3 KB 10k branches; ~2.3× throughput overhead vs native same scene; core 4/4 exact long horizon | Essential canonical layer; keep (optional crate) |
| C | B + scene construction/importers | 26/26 import checks; import median 2.5–3.5 ms process-level; unknown handling verified bridge-lake base refusal; scaled USD reproducible | Keep lightweight subset importers; full Scenic/OpenUSD/OpenModelica native dependencies not needed in runtime |
| D | C + automatic equation discovery | Sealed B=1000: 27/27 representable envs, 0 false refusals/silent wrong, 13/13 held-out representable; PySINDy same 8/8 on polynomial subset; parameter-fit supplied-truth baseline exact (easier task); expansion enabled 4/5 expansion envs fixed vs false refusal without | Keep discovery offline pipeline; bounded expansion valuable; full causality not claimed |
| E | D + adversarial validation | Internal detection 8/15 injected defects vs 0 without monitor; independent observations detected 10/15; 7 remained undetected internally; monitor overhead 0.17–0.23× sim time; stale cert/version detection verified | Keep selective validation + explicit residual origin; do not claim detection of consistent wrong laws |
| F | E + persistent mechanism memory | 4/4 memory tests; cache vs cold 8/8 both; ~5.4× faster construction (0.75 vs 4.1 ms), no observation-efficiency gain on tested simple structure; counterexample challenge blocks reuse | Keep simple parameter cache; no complex cache/Stitch |
| G | F + long-horizon consistency monitoring | 4/4 exact + 3/3 learned 10,000 decisions; delayed model false-accept diverges step 6; parameter-change first divergence step 213; hidden refusal | Keep monitor; add mandatory independent longer-horizon validation before trust |
| H | G + symbolic interoperability | Bridge demo bidirectional success, Graph IR rejects premature action, goal reached t=1.6 s; Graph IR core untouched; 4/4 memory/transport tests | Keep minimal bridge; no duplicated state engine |

## Additional comparisons
- **PySINDy vs local sparse regression:** both solved 8/8 polynomial environments; PySINDy native is strong reference but does not provide weak-form/expansion/hidden-state/Spatial IR compilation in this integration; local pipeline provides unified weak-form + expansion + refusal diagnosis.
- **Generic scene construction vs manually supplied models:** importers preserved supported properties (26/26) and removed manual JSON authoring; USD/Scenic subsets limited; no loss observed for documented properties.
- **Persistent memory vs cold discovery:** compute faster; observation efficiency equal (both 8/8) on this simple linear structure; earlier Phase17 interaction-efficiency result did not transfer as observation gain here.
- **Fixed verification vs selective verification:** selective expansion triggered 8/36 envs at B=1000 and fixed 4/5 expansion targets without running expansion on all; indiscriminate whole-world stress testing was not added (Phase20 lesson). Monitor checks declared invariants only; fixed full-state validation always runs (cheap 0.3 ms validation).
- **Native physics branching vs snapshot architecture:** Rapier has no cheap whole-world clone; our bincode snapshot/restore with shared immutable model gives deterministic branching at ~1.5 µs/branch (10k branches), vs ~0.46 ms recompile; core snapshots ~0.1 µs with shared Arc program.
- **Components flagged to reconsider/remove:** full Scenic/OpenModelica runtime dependencies (keep offline only); OpenUSD native dependency (subset parser covers tested needs; native usd-core only for authoring/QA); complex multi-latent hypothesis search (weak evidence); monitor per-frame JSON traces overhead in CLI (do not use CLI for high-throughput loops; use benches).
