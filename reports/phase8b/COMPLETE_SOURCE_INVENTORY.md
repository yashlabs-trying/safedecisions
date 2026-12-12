# Source inventory

Scope covers the code roots src, tests, scripts and examples at the final revision.
File ranges are inclusive. Heading codes use A for retained core, B for scaling-sensitive,
F for test or benchmark, G for experimental, H for policy-sensitive and I for incomplete.
Classifications are primary review areas, not assurance ratings. Script entries list
main definitions or executable scope. Historical shell and provider scripts are retained
for provenance and are not part of the supported pilot boundary.

| File and lines | Class | Responsibility or entry points |
|---|---|---|
| `src/assign.rs:1–338` | B | Matching and precedence |
| `src/bench.rs:1–375` | F | Benchmark CLI |
| `src/compile.rs:1–1767` | H | Symbols, grounding, expressions |
| `src/exec.rs:1–526` | H | Reference and incremental transitions |
| `src/expr.rs:1–969` | H | Tokenizer, parser, evaluator |
| `src/ir.rs:1–182` | H | Versioned domain schema |
| `src/lib.rs:1–66` | A | Exports and typed errors |
| `src/main.rs:1–599` | H | CLI dispatch |
| `src/search.rs:1–729` | B | Search algorithms |
| `src/state.rs:1–170` | B | COW storage |
| `src/taskgen.rs:1–366` | F | Task generation |
| `src/value.rs:1–193` | H | Scalar operations |
| `src/verify.rs:1–652` | H | Safety and counterexamples |
| `tests/adversarial.rs:1–107` | F | compile L7, malformed_json_is_rejected L12, deep_nesting_fails_gracefully L17, out_of_bounds_state_value_is_rejected L97 |
| `tests/assignment_contract.rs:1–54` | F | matching_requires_exact_semantics L5 |
| `tests/cow.rs:1–73` | F | v L4, fork_isolates_writes L9, hash_tracks_mutations_and_roundtrips L24, same_detects_value_differences L68 |
| `tests/differential.rs:1–213` | F | inference_spec L28, synthetic L33, synthetic_agg L60, differential_aggregates_wide L211 |
| `tests/expr_semantics.rs:1–57` | F | compile L6, negative_literal_precondition_is_folded_correctly L11, boolean_not_is_folded_correctly L27, double_negation_and_real_literals L44 |
| `tests/hardening.rs:1–142` | F | terminal L7, terminal_is_checked_but_never_extended L20, invalid_initial_state_cannot_be_certified L53, unicode_and_long_input_are_rejected_without_panics L139 |
| `tests/search.rs:1–112` | F | counter_prog L7, cfg L26, bfs_finds_shortest_plan L39, unsafe_successors_are_pruned L92 |
| `tests/verification.rs:1–158` | F | inference L7, by_label L12, immediate_safe_but_future_unsafe L17, compile_rejects_aggregate_self_reference L147 |
| `scripts/abstraction_profile.py:1–50` | F | main L10 |
| `scripts/action_learning.py:1–184` | G | db_at L19, collect L32, metrics L72, main L100 |
| `scripts/adversarial_world.py:1–74` | F | main L11 |
| `scripts/agent_bench.py:1–609` | F | cli L35, subprocess_run L45, pick L50, main L522 |
| `scripts/agent_eval.py:1–289` | G | run L38, goal_reached L50, load_task L71, main L192 |
| `scripts/agent_summary.py:1–48` | F | cat L7 |
| `scripts/check_g.py:1–37` | F | goal_reached L13 |
| `scripts/compare_bench.py:1–21` | F | Top-level experiment |
| `scripts/cost_measure.py:1–75` | F | med L14 |
| `scripts/deepseek_agent.py:1–183` | G | load_key L29, api_call L43, summarize L97, main L120 |
| `scripts/deepseek_extra.py:1–75` | G | main L20 |
| `scripts/deepseek_metrics.py:1–124` | G | agg L25, pair L59 |
| `scripts/drift_qualification.py:1–294` | F | timed L21, make_file_db L27, sqlite_setup L36, main L268 |
| `scripts/fidelity_router.py:1–95` | F | route L28, main L38 |
| `scripts/fix_g.py:1–68` | F | goal_reached L16 |
| `scripts/freshness.py:1–140` | F | sha L22, file_sha L30, sqlite_parts L40, engine_digest L139 |
| `scripts/git_world.py:1–437` | F | cli L29, init_chain L39, build_spec L46, main L399 |
| `scripts/inspect_git.py:1–11` | F | Top-level experiment |
| `scripts/inspect_learning.py:1–9` | F | Top-level experiment |
| `scripts/inspect_sqlite.py:1–9` | F | Top-level experiment |
| `scripts/model_batch_probe.py:1–35` | G | Top-level experiment |
| `scripts/model_probe.py:1–33` | G | Top-level experiment |
| `scripts/offline_check.sh:1–16` | F | Shell benchmark or build helper |
| `scripts/ortools_smoke.py:1–10` | F | Top-level experiment |
| `scripts/phase1_ab.sh:1–32` | F | Shell benchmark or build helper |
| `scripts/phase1_ablate.sh:1–15` | F | Shell benchmark or build helper |
| `scripts/phase1_baseline.sh:1–7` | F | Shell benchmark or build helper |
| `scripts/phase1_bench_after.sh:1–19` | F | Shell benchmark or build helper |
| `scripts/phase1_bench_run.sh:1–9` | F | Shell benchmark or build helper |
| `scripts/phase1_benchspec.sh:1–10` | F | Shell benchmark or build helper |
| `scripts/phase1_finalbench.sh:1–23` | F | Shell benchmark or build helper |
| `scripts/phase1_focus.sh:1–25` | F | Shell benchmark or build helper |
| `scripts/phase1_focus100.sh:1–28` | F | Shell benchmark or build helper |
| `scripts/phase1_intbench.sh:1–15` | F | Shell benchmark or build helper |
| `scripts/phase1_metrics.py:1–68` | F | load L7, domain_stats L18, al_all L37 |
| `scripts/phase2_metrics.py:1–61` | F | Top-level experiment |
| `scripts/phase3_counterfactual.py:1–33` | F | Top-level experiment |
| `scripts/phase3_deepseek_sealed.py:1–93` | G | main L15 |
| `scripts/phase3_suite.py:1–128` | F | build_task L30, select L52, main L72 |
| `scripts/phase4_audit.py:1–131` | F | raw_sql_goal L15, git_version L42, raw_git_goal L51, main L73 |
| `scripts/phase4_cpsat.py:1–299` | F | ground_actions L21, build_model L40, solve_task L217, main L243 |
| `scripts/phase4_mini_swe.py:1–237` | G | get_qwen L33, SqliteEnvironment L44, LocalQwen L69, main L204 |
| `scripts/phase4_pddl.py:1–181` | F | val_obj L18, make_domain L22, make_problem L53, main L127 |
| `scripts/phase4_planner_sqlite.py:1–23` | F | Top-level experiment |
| `scripts/phase4_snapshot.py:1–260` | F | SqlSnap L27, GitSnap L89, action_list L152, main L227 |
| `scripts/phase4_suite.py:1–93` | F | run_planner L29, main L53 |
| `scripts/phase5_common.py:1–259` | F | _match L21, make_task L40, build_tasks L82, plan_labels L239 |
| `scripts/phase5_cpsat.py:1–92` | F | solve L15, main L71 |
| `scripts/phase5_dynamic.py:1–37` | F | main L15 |
| `scripts/phase5_fidelity.py:1–77` | F | random_state L15, predict L26, main L31 |
| `scripts/phase5_gen.py:1–10` | F | Top-level experiment |
| `scripts/phase5_pddl.py:1–104` | F | domain L18, problem L33, parse_plan L40, main L86 |
| `scripts/phase5_planner.py:1–72` | F | run L17, main L47 |
| `scripts/phase5_run.py:1–44` | F | run L18, main L25 |
| `scripts/phase5_scaling.py:1–39` | F | main L16 |
| `scripts/phase5_scaling_big.py:1–17` | F | Top-level experiment |
| `scripts/phase5_snapshot.py:1–64` | F | clone L14, run L18, main L47 |
| `scripts/phase6_blind.py:1–59` | F | main L15 |
| `scripts/phase6_correctness.py:1–38` | F | main L14 |
| `scripts/phase6_dynamic.py:1–36` | F | main L15 |
| `scripts/phase6_historical.py:1–37` | F | main L15 |
| `scripts/phase6_phase3.py:1–22` | F | Top-level experiment |
| `scripts/phase6_profile.py:1–22` | F | stats L6 |
| `scripts/phase6_retest.py:1–43` | F | main L14 |
| `scripts/phase6_run.py:1–39` | F | run L17, main L24 |
| `scripts/phase6_scale500.py:1–9` | F | Top-level experiment |
| `scripts/phase6_scaling.py:1–32` | F | main L15 |
| `scripts/phase7_cross.py:1–129` | F | make_tasks L22, make_spec L35, run_task L68, main L115 |
| `scripts/phase7_deployment.py:1–133` | F | make_tasks L20, make_spec L38, run_task L68, main L119 |
| `scripts/phase7_filesystem.py:1–133` | F | make_tasks L22, make_spec L42, apply_files L71, main L119 |
| `scripts/phase7_gitdb.py:1–41` | F | main L16 |
| `scripts/phase7_make_profile.py:1–6` | F | Top-level experiment |
| `scripts/phase7_manifest.py:1–27` | F | load L6 |
| `scripts/phase7_profile.py:1–7` | F | Top-level experiment |
| `scripts/phase8_allocate.py:1–125` | H | allocate L7 |
| `scripts/phase8_cases.py:1–62` | F | case L22, development L52 |
| `scripts/phase8_checks.py:1–83` | F | isolation L9, checks L33 |
| `scripts/phase8_compare.py:1–126` | F | stats L20, solve L28, explore L34, main L105 |
| `scripts/phase8_contract.py:1–99` | H | translate L11, reference L30, test L45 |
| `scripts/phase8_fidelity.py:1–124` | F | assignments L14, sequence L50, main L92 |
| `scripts/phase8_industry.py:1–163` | F | downward L20, sequential L62, matching L85, main L139 |
| `scripts/phase8_profile.sh:1–24` | F | Shell benchmark or build helper |
| `scripts/phase8_recover.py:1–114` | H | apply_event L14, local L40, test L65 |
| `scripts/phase8_regression.py:1–73` | F | manifest L17, assignment L21, run L31 |
| `scripts/phase8_run.py:1–294` | H | domain L20, verify L95, invoke L163, main L273 |
| `scripts/phase8_scale.py:1–78` | F | build L18, limits L29, main L34 |
| `scripts/phase8_service.py:1–64` | F | request L11, read_app L24, Handler L41 |
| `scripts/phase8_world.py:1–348` | H | table_data L42, require L46, World L51, fixture L341 |
| `scripts/phase8b_audit.py:1–72` | F | measure L24, sbom L59 |
| `scripts/phase8b_client.py:1–59` | H | submit L14, unique L38 |
| `scripts/phase8b_dependencies.py:1–60` | F | output L14, packages L18, main L40 |
| `scripts/phase8b_pair.py:1–57` | F | compare L14 |
| `scripts/phase8b_retest.py:1–72` | F | Replay frozen inputs with isolated outputs |
| `scripts/phase8b_stress.py:1–59` | F | stress L15 |
| `scripts/plan_stats.py:1–43` | F | plan_stats L10 |
| `scripts/qwen_extra.py:1–69` | G | main L18 |
| `scripts/receipts.py:1–143` | F | _sha L19, make_receipt L23, revalidate L47, guarded_git_execute L126 |
| `scripts/smoke.sh:1–16` | F | Shell benchmark or build helper |
| `scripts/sqlite_world.py:1–570` | F | cli L27, init_chain L37, build_spec L44, main L529 |
| `scripts/summarize.py:1–20` | F | Top-level experiment |
| `scripts/test_adapter.py:1–40` | F | Top-level experiment |
| `scripts/upstream_bench.py:1–185` | F | now L36, build L40, grounded_count L52, run L87 |
| `examples/phase8_profile.rs:1–47` | F | ms L6, main L10 |
