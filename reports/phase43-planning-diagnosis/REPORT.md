# Phase 43 — Planning diagnosis report

**Answers first:** (1) **Frozen Phase42 and Phase43 revision reached 0/20 real public goals; the one-step greedy diagnostic reached 1/20 goals (`BY4YK`, 2 actions, +1 raw point).** (2) The strongest demonstrated causes of the original zero are: **the learned transition model rarely supplies a usable path, and the frozen BFS prunes every non-goal intermediate state after depth 1 because it rejects moves whose wrong-target-cell count does not strictly decrease**. The local detour control reproduces this: scripted and known-rule revision solve; frozen known-rule planner loops/fails. A second demonstrated defect is that legal range-format clicks were converted to `noop`; fixed in Phase43 dispatcher so scripted click-select now passes. (3) **Retain the one-step model-greedy public policy (it earned the only public planning point, BY4YK) and next add a selected-object/latent-state-aware action model**; do not rely on stateless BFS alone. Revision BFS-pruning fix improved local detour but did not improve public score (stayed 0/20).

## Reproduction/freeze
Branch `research/phase43-planning-diagnosis` from exact Phase42 v3 commit `35a99a4`; Phase42 v3 manifest/config verified (`raw/full_public_v3`, planning 0/20, CD -4, MFP -1). Runner `d0d4e925...`, seed 0, text, 100 project ceiling, same planning parser/dispatcher/search/completion. Fresh frozen run all20 planning: **0/20 raw, 20 quit zero** (compare per-task v3: all zero; action traces differ on click legality/stall instrumentation but no accomplished goal). Frozen settled planning records show 6/20 zero actions (empty/failed candidate -> immediate quit), others 6–10 heuristic/model actions with mismatch unchanged at header values; two tasks had 0 survivors and immediate quit. All quits were deliberate `planning_no_supported_path`, not runner/scorer loss; goal was parsed and Act/Feedback reached.

## Decisive local controls (same adapter, goal parser, dispatcher, completion)
| Fixture | Scripted legal solution | Frozen planner known rules | Revision planner known rules | Learned rules |
|---|---|---|---|---|
| Direct path (3 moves) | PASS 3 actions | PASS 3 | PASS 3 | PASS 3 |
| Detour around wall (5 moves) | PASS 5 | **FAIL** (moves left into wall; 7 actions) | **PASS 5** (up,left,left,left,down) | **PASS 5** |
| Masked goal / required empty cell + unwanted unhighlighted diff | PASS 1 | PASS 1 | PASS 1 | PASS 1 |
| Unreachable enclosed goal | expected fail (no goal) | expected fail (no goal) | expected fail (no goal) | expected fail (no goal) |
| Click-to-select two objects | **PASS 3** (`click`, left,left) | **FAIL** | **FAIL** | **FAIL** (missing selected-object state/primitive; plain click map cannot express click-as-controller) |

Full traces/first failures in `local_controls.json`. The direct/masked controls rule out coordinate/goal/mask parsing as the original cause. Unreachable stops without false success. Click-to-select identifies a genuine missing primitive/state-dedup gap beyond the one BFS fix; it remains unresolved for planner success.

## One fix: revision BFS
**Failure:** Phase42 BFS pruned any successor with `mismatch >= current` once path nonempty. For a single moved object, wrong-cell count stays 1 until the final goal cell, deleting all multi-step paths; local 5-step detour fails. Revision removes mismatch-based pruning, uses visited-grid dedup/depth≤5/nodes≤1500, includes occupied clicks (while preserving legal action names), and raises non-frozen stall tolerance; dispatcher accepts legal click-range actions. No task IDs/answers/program constants used. Frozen local detour fails; scripted, known-revision, and learned-revision pass; fresh local layouts (different positions/walls not public tasks) passed. Public revision: **0/20** (all quit), so this fix alone does not transfer.

## Missing greedy comparison (all 20 live)
| Planner | Official points /20 | Goals gained/lost vs Phase42 | Median actions | Median / p95 planning time |
|---|---:|---:|---:|---|
| Phase42 frozen | 0 | — | 6 | 0.719 / 0.994 s (whole-task wall proxy; sum 14.9 s) |
| One-step greedy | **+1** | **+1 (`BY4YK`)** | 21 | 0.722 / 1.154 s (sum 15.4 s) |
| Phase43 revision | 0 | 0 | 30 | 0.774 / 1.305 s (sum 17.0 s) |

**BY4YK** greedy: initial mismatch 2; first action heuristic/model greedy; reached goal in **2 real actions**, official reward **+1**. Frozen/revision did not reach in 6/30 actions and quit0. Action trace and record in raw task dirs. No losses on public (none had goals). Greedy uses same fixed exploration learner/legal actions/100 ceiling; when no model predicts, it uses the same centroid fallback as frozen. Separation of startup/fitting/search/execution: env/runner startup dominates (~0.60–0.70 s); fitting+search in all public tasks was sub-millisecond to low-ms; median planning wall excludes startup unavailable separately. Nodes: revision max53, frozen max7, greedy one-step no BFS (0 nodes); no time/node-limit terminations observed (all quit via no path/stall, not budget).

## Per-task evidence
`per_task.json` all20 rows: task/program, rewards/categories, actions, initial/best mismatch, first method, nodes, wall, reason. `analysis.json` summary and limitations. `failure_matrix.csv` also written alongside. **UNRESOLVED:** privileged known-model public diagnostic; click-to-select primitive/state; why revision BFS did not select the 2-action BY4YK path while greedy did (revision chose model_bfs first; needs replay of BY4YK candidate traces).
