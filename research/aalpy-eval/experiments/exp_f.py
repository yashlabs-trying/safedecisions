"""Test F: long-horizon simulation fidelity, refinement and planner-driven execution."""
from __future__ import annotations

import json
import statistics
import sys
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite import (
    HiddenAfterThreeEnv,
    ParamFSEnv,
    ParamResourceEnv,
    ParamQueueEnv,
    ParamSWEEnv,
    PolarityDriftEnv,
    ToggleCounterEnv,
)
from harness.core import (
    canonical,
    model_from_dict,
    model_stats,
    run_active_learning,
    trajectory_fidelity,
)

RESULTS = ROOT / "results"
A_MODELS = ROOT / "learned_models" / "A"
HORIZONS = [1, 10, 100, 1000, 10000]
SEEDS = [7, 17, 27]


def load(name):
    return model_from_dict(json.loads((A_MODELS / f"{name}.json").read_text()))


def build_models():
    drift_env = PolarityDriftEnv("f_polarity_drift", "state_machines", seed=20261214)
    drift_env._apply_drift()
    drift_env.reset()
    return [
        {"name": "sm_toggle_counter", "env": ToggleCounterEnv("f_toggle", "state_machines", seed=20261214),
         "model": load("sm_toggle_counter"), "kind": "exact", "goal": '"count":2'},
        {"name": "sm_hidden_after_three", "env": HiddenAfterThreeEnv("f_hidden", seed=20261214, threshold=3),
         "model": load("sm_hidden_after_three"), "kind": "exact", "goal": '"last":"overdrive"'},
        {"name": "fs_v1_cap3", "env": ParamFSEnv("f_fs", n_files=1, max_write=2, capacity=3, seed=20261214),
         "model": load("fs_v1_cap3"), "kind": "exact", "goal": '"total":3'},
        {"name": "sw_v1_require_config", "env": ParamSWEEnv("f_swe", deps_needed=1, require_config=True, seed=20261214),
         "model": load("sw_v1_require_config"), "kind": "exact", "goal": '"last_pass":true'},
        {"name": "res_v1_cap2", "env": ParamResourceEnv("f_res", cap_per_replica=2, initial_replicas=1, max_replicas=3, seed=20261214),
         "model": load("res_v1_cap2"), "kind": "exact", "goal": '"capacity":4'},
        {"name": "dist_v3_omitted_delay",
         "env": ParamQueueEnv("f_dist", delay=3, queue_cap=2, done_mod=4, hide_cooldown=True, seed=20261214),
         "model": load("dist_v3_delay3_hidden"), "kind": "stress_omitted_mechanism", "goal": '"done":1'},
        {"name": "polarity_omitted_drift",
         "env": drift_env, "model": load("sm_polarity_drift"),
         "kind": "stress_drifted_actuator", "goal": '"value":2'},
    ]


def bfs_plan(model, goal_substring, max_depth=20):
    alphabet = list(model.get_input_alphabet())
    start = model.initial_state
    q = deque([(start, [])])
    seen = {id(start)}
    while q:
        state, path = q.popleft()
        if len(path) >= max_depth:
            continue
        for a in alphabet:
            if a not in state.transitions:
                continue
            out = state.output_fun[a]
            nxt = state.transitions[a]
            new_path = path + [a]
            if goal_substring in out:
                return new_path
            if id(nxt) not in seen:
                seen.add(id(nxt))
                q.append((nxt, new_path))
    return None


def execute_plan(model, env, plan, goal_substring):
    env.reset_counters()
    env.reset()
    model.reset_to_initial()
    correct = 0
    mismatches = []
    goal_output = None
    for i, a in enumerate(plan):
        true_out = canonical(env.step(a))
        pred = model.step(a)
        goal_output = true_out
        if pred == true_out:
            correct += 1
        else:
            if len(mismatches) < 3:
                mismatches.append({"step": i + 1, "action": a, "true": true_out, "pred": pred})
    return {"plan_length": len(plan), "steps_correct": correct,
            "plan_prediction_accuracy": correct / len(plan) if plan else None,
            "mismatches": mismatches, "final_observed_output": goal_output,
            "goal_reached_in_env": bool(goal_output is not None and goal_substring in goal_output)}


def open_loop_eval(model, env, horizon, seeds):
    results = []
    for seed in seeds:
        results.append(trajectory_fidelity(model, env, horizon, seed=seed))
    accs = [r["accuracy"] for r in results]
    first_errors = [r["first_error_step"] for r in results if r["first_error_step"] is not None]
    return {
        "seeds": seeds,
        "accuracy_mean": statistics.mean(accs) if accs else None,
        "accuracy_min": min(accs) if accs else None,
        "complete_trajectory_fraction": sum(1 for r in results if r["complete_trajectory_correct"]) / len(results),
        "median_first_error_step": statistics.median(first_errors) if first_errors else None,
        "longest_correct_prefix": max((r["first_error_step"] - 1 if r["first_error_step"] is not None else horizon) for r in results),
        "per_seed": results,
    }


def closed_loop_eval(model, env, horizon, seeds, refine_budget=5000, time_budget=6.0):
    """Open-loop until first divergence, then one active refinement and post-refinement re-evaluation."""
    per_seed = []
    for seed in seeds:
        # reproduce a single trajectory and capture the first divergence prefix
        import random
        rng = random.Random(seed)
        env.reset_counters()
        env.reset()
        model.reset_to_initial()
        alphabet = list(env.available_actions())
        actions, outputs = [], []
        first_err = None
        for i in range(horizon):
            a = rng.choice(alphabet)
            true_out = canonical(env.step(a))
            pred = model.step(a)
            actions.append(a)
            outputs.append(true_out)
            if pred != true_out:
                first_err = i + 1
                break
        rec = {"seed": seed, "first_error_step": first_err, "pre_refinement_actions": len(actions)}
        if first_err is not None:
            samples = [{"inputs": actions, "outputs": outputs}]
            new_model, metrics, qlog, _ = run_active_learning(
                "lstar", env, budget=refine_budget, time_budget=time_budget,
                oracle_kind="state_prefix", seed=seed, max_learning_rounds=30, samples=samples)
            rec["refinement"] = {
                "real_actions": metrics["real_actions"], "elapsed_s": metrics["elapsed_s"],
                "aborted": metrics["aborted"], "learned_model": metrics["model"],
                "queries_learning": metrics["queries_learning"],
            }
            if new_model is not None:
                post = trajectory_fidelity(new_model, env, horizon, seed=seed + 500)
                rec["post_refinement"] = post
        per_seed.append(rec)
    post_accs = [r["post_refinement"]["accuracy"] for r in per_seed if "post_refinement" in r]
    return {"per_seed": per_seed, "seeds_with_refinement": sum(1 for r in per_seed if "refinement" in r),
            "post_refinement_accuracy_mean": statistics.mean(post_accs) if post_accs else None}


def main():
    RESULTS.mkdir(exist_ok=True)
    cases = build_models()
    out_rows = []
    t0 = time.perf_counter()
    for case in cases:
        env, model = case["env"], case["model"]
        rows = []
        for horizon in HORIZONS:
            ol = open_loop_eval(model, env, horizon, SEEDS)
            cl = closed_loop_eval(model, env, horizon, SEEDS) if horizon >= 100 else {
                "per_seed": [], "seeds_with_refinement": 0, "post_refinement_accuracy_mean": None,
                "note": "closed-loop refinement measured for horizons >=100"}
            rows.append({"horizon": horizon, "open_loop": ol, "closed_loop_refinement": cl})
        plan = bfs_plan(model, case["goal"])
        plan_res = execute_plan(model, env, plan, case["goal"]) if plan else {"plan": None}
        if plan:
            plan_res["plan"] = plan
        row = {
            "name": case["name"], "kind": case["kind"], "model_stats": model_stats(model),
            "goal": case["goal"], "planner": plan_res, "horizons": rows,
        }
        # explicit omitted-mechanism probe for dist_v3
        if case["name"] == "dist_v3_omitted_delay":
            probe_word = ["enqueue", "process", "process", "process", "process"]
            env.reset(); model.reset_to_initial()
            mismatches = []
            for i, a in enumerate(probe_word):
                t = canonical(env.step(a)); p = model.step(a)
                if t != p:
                    mismatches.append({"step": i + 1, "action": a, "true": t, "pred": p})
            row["known_cex_probe"] = {"word": probe_word, "mismatches": mismatches}
        out_rows.append(row)
        print(f"{case['name']:26s} " + " ".join(
            f"H={h['horizon']}:acc={h['open_loop']['accuracy_mean']:.4f},err={h['open_loop']['median_first_error_step']}"
            for h in rows), flush=True)
    out = {"horizons": HORIZONS, "seeds": SEEDS,
           "definitions": {
               "open_loop": "frozen learned model and independent env receive identical random action sequences",
               "closed_loop_refinement": "on first mismatch, one active L* refinement (budget 5000 real actions) with the divergent trace as sample; post-refinement evaluated on a fresh trajectory",
               "planner_driven": "minimal BFS research planner over the learned Mealy model to reach a target observable substring, executed on the independent env",
           },
           "wall_s": time.perf_counter() - t0, "rows": out_rows}
    (RESULTS / "test_f_long_horizon.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print("wall", round(out["wall_s"], 2))


if __name__ == "__main__":
    main()
