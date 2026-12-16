# Discovery and Identification Funnel
## Historical21 fixed-candidate funnel (Phase25 D candidates frozen)
| Stage | Count | Notes |
|---|---:|---|
| Environments | 21 | dual-model subset from Phase25 group3 D raw |
| Candidate populations exist | 21/21 | rebuilt exactly; all have symbolic+Spatial |
| Correct/completable candidate present | 20/21 | 1 both-wrong env; oracle complete80=20 |
| Experiment-based distinguishing sequence found | 14/21 | shortest1–4; 7 bounded-equivalent within search bound |
| Reachable real distinguishing sequence executed | 14/21 | cost1.57 mean actions; all executed from root |
| Selected model survives 80 | 20/21 (budget≥5 active; original/simplest/oracle20; budget0 active6) | zero avoidable false selection; unavoidable1 both-wrong |
| Selected model survives 1000 | 17/21 | candidate quality limit |
| Correct missing-model detection | 0/1 | both-wrong env falls back to a model; missing model not detected |
| Reusable knowledge | 0 | no learning/rival memory tested |
## Fresh sealed26 funnel (30 new-seed instances)
Environments30 → frozen D candidate population exists27 (3 timeout/no model) → candidates singleton23, pairs4 → oracle completable7 → selection complete80=7 for original/simplest/pairwise/AAMI/oracle (active budget0=6) → complete1000=4–5 → missing-model detection/abstention: none (no candidates abstained3/30; both-wrong candidate pairs etc) → reusable knowledge0.
## Largest lost stage
Historical dual selection loses only candidate-quality (3 envs fail1000,1 both-wrong absent model); active algorithm fixes candidate choice. Fresh sealed26 loses overwhelmingly before selection: 26/30 envs lack a completable candidate (presence/singleton/wrong model); candidate generation and missing-hypothesis reconstruction are the largest bottleneck, not selector. Selection algorithm cannot compensate for absent hypotheses. Phase26 priority target met mechanically only on a subset already solved by zero-action heuristic; no fresh generalization gain.
