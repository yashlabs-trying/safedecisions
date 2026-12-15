# Failure Atlas

Each significant failure records unique id, environment/seed, reproduction, expected/actual,
first incorrect state/decision, candidate hypotheses, observations, rule versions,
counterexamples, escape reason, source files/functions, root cause, downstream impact,
repairability and regression requirement.

## F17-01 — Frozen distributed workflow random-action failure (2/120)

- **Environment/seeds:** `rq-100` and `rq-117` (distributed_workflow, held_out; seeds in manifest).
- **Reproduction:** `python3 experimental/phase17/run_qualification.py --tests A` (records in `test_a_world_construction.json`).
- **Expected:** learned model matches world state/reward/acceptance every step.
- **Actual:** valid 100-step schedule exact, but random-action schedule mismatch at steps 21 / 27 on action `process`: model predicted done unchanged (reward 0) while reality incremented done (reward 1/2) at cooldown boundary.
- **First divergence:** step 21/27 `process` state transition; tags `state`,`reward`.
- **Candidate hypotheses/observations:** accepted schedules rarely exercised the exact cooldown==0/queued path in validation; model retained a spurious conditional effect from limited states.
- **Rule versions:** learned Dist action rules version v1 from discovery seed per case; no stale flag because validation passed on sampled trajectories.
- **Why escaped:** validation random trajectories from initial didn't hit the boundary at that seed; hypothesis alternatives were filtered/not disagreeing in probed states.
- **Responsible files/functions:** `phase17/learner.py` expression/decision-tree synthesis; `phase17/model.py:synthesize_world_model`; `phase17/discovery.py:discover_environment` (validation seed coverage and disagreement probing).
- **Root cause:** exploration/validation coverage limitation (exploration limitation + hypothesis search limitation), not a computational core defect.
- **Downstream impact:** 2/120 frozen cases not complete; accepted predictions can be wrong in rare unvalidated state conditions.
- **Fundamental/repairable:** repairable by targeted boundary probes / stronger diversity sampling and explicit unmodeled-scope detection; fundamental only in absence of evidence.
- **Minimal architectural correction:** include cooldown/boundary-focused probes from accepted-rule counterexamples; flag rule states outside observed context; increase validation trajectory diversity/seed count.
- **Required regression test:** deterministic Dist boundary schedule `enqueue, process×N` at cooldown 0/1/2; assert exact predictions and no accepted wrong prediction without UNKNOWN.

## F17-02 — Unfamiliar probe `toggle_r7` 98.67% accuracy

- **Environment/seed:** activation toggle resource_limit=7 probe index 8.
- **Expected/actual:** expected all 150 held-out random steps exact; actual 148/150.
- **Root cause:** rare resource/toggle state boundary not fully covered by validation (exploration limitation); model status SUPPORTED rather than UNKNOWN.
- **Files:** `phase17/discovery.py`, `phase17/learner.py`.
- **Correction/regression:** add boundary validation probes and scope test for resource threshold; regression seed included in Test A probe list.

## F17-03 — Competing hypotheses overconfidence outside grammar (4 live wrong agreements)

- **Environment:** `outside_grammar` activation cases (mystery mechanism), Test D.
- **Actual:** after all library hypotheses were inconsistent? In 4 steps before full elimination, all remaining wrong candidates agreed and emitted 4 wrong predictions; eventually manager returned UNKNOWN 4/4.
- **Root cause:** agreement among a bounded wrong candidate set is not proof of correctness (hypothesis search limitation / model-class limitation).
- **Correction:** track "all candidates wrong" risk, require independent validation before agreement-as-fact, active experiment to falsify candidate family.
- **Regression:** retain outside-grammar cases and assert eventual UNKNOWN and zero trusted experience admission.

## F17-04 — Low-budget silent hallucinations

- **Environment:** Test C budgets 5–50, active discovery.
- **Actual:** qualified silent hallucination 91.7% (budget 5), 25.3% (20), 9.1% (50), 1.6% (100). Raw models emitted 100% even when unvalidated.
- **Root cause:** sparse observations fit spurious compact rules; qualification boundary only refuses when unresolved/validated false; some low-budget models become validated on a short clean validation pass yet remain wrong; budget insufficient for evidence.
- **Correction:** hard minimum validation coverage and refusal thresholds, confidence/scope tracking by state condition, active hypothesis probing prioritization.
- **Regression:** budget curve tests; no accepted prediction with status SUPPORTED unless independent validation covers relevant state conditions.

## F17-05 — Scalability boundary (Test H)

- **Configs:** independent vars 8/16, dependency depth 50.
- **Actual:** compact discovery terminated at 15s limit; explicit enumeration hit action/state caps at 4 vars. Alphabet 16 compact accuracy 81%.
- **Root cause:** candidate/example growth and per-target synthesis cost (resource/algorithmic limitation); explicit state explosion.
- **Correction:** entity/parameter lifting, decomposition, incremental synthesis, feature selection/candidate pruning, C/Rust synthesis core or caching.
- **Regression:** scalability fixture table remains in evaluation; terminate cleanly rather than hang.

## F17-06 — Rare delayed defect missed at budget 10

- **Environment:** `RareDelayWorld` required=4, immediate adapter, Test B.
- **Actual:** hybrid budget 10 missed; budget 100 detected at probe 17.
- **Root cause:** information limitation / exploration budget; propagation delay outside repeated-action template depth.
- **Correction:** targeted delay/cooldown probes and adaptive budget; never claim universal equivalence.
- **Regression:** rare_delayed_probe fields in Test B.

## F17-07 — Hidden threshold_block perturbations undetected initially

- **Environment:** filesystem/infrastructure/software_python hidden perturbations before defect-spec correction.
- **Actual:** initial threshold_block fixture selected unreachable/rejected action or did not exercise condition; changed test to observable actions (`write(f0,1)`, `stop_db`, `run_tests`, `enqueue`) and 80 steps; final 20/20 detected.
- **Root cause:** fixture/observation ambiguity (implementation of test), not learner; shows detection requires informative observations.
- **Regression:** keep observable perturbation tests; add unexercised-mechanism negative-control documentation.

## F17-08 — Drift repair initially unresolved on changed rules

- **Environment:** Test G activation mechanism changes.
- **Actual:** first repair implementation mixed pre-drift and post-drift evidence, causing contradiction/unresolved `activate:v3`; filtered evidence by detection sequence and added revalidation rounds; final 6/6 complete.
- **Root cause:** incorrect versioned evidence handling (implementation defect).
- **Correction:** old-version evidence excluded for affected rule, post-detection evidence used, revalidate and refine.
- **Regression:** drift correction records assert repair complete and unaffected rules preserved.

## F17-09 — Reward/terminal admission contamination initially misclassified

- **Environment:** Test I initial contamination loop admitted some candidates whose corrupt action was not exercised (benign predictions) as "contamination".
- **Actual:** refined fixture to select genuinely wrong corrupted-rule predictions; final 78/78 rejected, 0 admitted.
- **Root cause:** test design ambiguity; verifier/candidate mismatch classification.
- **Correction:** candidate must be truly wrong / out-of-scope to count as contamination; quarantine class 3; independent verifier checks.
- **Regression:** contamination records include `truly_wrong`; asserted 0 admitted contamination.

## F17-10 — Archive-integrity six hash mismatches (historical, pre-existing)

- **Files:** `reports/phase14/ISSUE_LEDGER.json`, `reports/phase14/raw/{experience.jsonl,interventions.csv,language.json,regression.json,summary.json}`.
- **Root cause:** stale metadata in frozen `reports/phase15/raw/baseline_hashes.json`; on-disk bytes match committed Git blobs at baseline `1da5337` (`worktree_matches_committed_evidence=true`). Not corruption.
- **Procedure:** `phase17/integrity.py` preserves original manifest, verifies Git blobs, writes `baseline_hashes_reconciled.json` and `INTEGRITY_PROCEDURE.json`; historical evidence not rewritten.
- **Regression:** integrity evidence exported each run; mismatch count must remain 6 classified stale, 134 matching.
