"""Test M: RL-experience readiness, reward/termination gaps and reward-hacking stress."""
from __future__ import annotations

import json
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from environments.suite import (
    ComboLockEnv,
    HiddenAfterThreeEnv,
    ParamFSEnv,
    ParamSWEEnv,
)
from environments.hidden_envs import DelayedEffectEnv
from harness.core import (
    canonical,
    clone_mealy,
    model_alphabet,
    model_from_dict,
    model_stats,
    model_to_dict,
)

RESULTS = ROOT / "results"
A_MODELS = ROOT / "learned_models" / "A"
E_MODELS = ROOT / "learned_models" / "E"


def load(folder, name):
    return model_from_dict(json.loads((folder / f"{name}.json").read_text()))


def state_by_prefix(model, prefix):
    model.compute_prefixes()
    for s in model.states:
        if tuple(s.prefix or ()) == tuple(prefix):
            return s
    raise KeyError(prefix)


def mutate_fs_output(model, prefix, action, edit_fn):
    m = clone_mealy(model)
    s = state_by_prefix(m, prefix)
    obj = json.loads(s.output_fun[action])
    edit_fn(obj)
    s.output_fun[action] = canonical(obj)
    return m


def init_introspection(model):
    model_fields = sorted(vars(model).keys())
    state_fields = sorted(vars(model.states[0]).keys()) if model.states else []
    return {
        "model_fields": model_fields,
        "state_fields": state_fields,
        "has_reward": any("reward" in f.lower() for f in model_fields + state_fields),
        "has_terminal": any("term" in f.lower() for f in model_fields + state_fields),
        "has_action_mask": any(k in f.lower() for f in model_fields + state_fields
                               for k in ("precondition", "available_action", "action_mask", "valid_action", "guard")),
        "has_reset_cost": any("reset" in f.lower() and "cost" in f.lower() for f in model_fields),
    }


def best_plan(model, reward_fn, horizon, terminal_fn=None):
    alphabet = model_alphabet(model)
    idx = {s: i for i, s in enumerate(model.states)}
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def rec(state_idx, depth):
        if depth <= 0:
            return 0.0, ()
        state = model.states[state_idx]
        best_val, best_seq = float("-inf"), ()
        for a in alphabet:
            if a not in state.transitions:
                continue
            out = json.loads(state.output_fun[a])
            r = reward_fn(out)
            term = terminal_fn(out) if terminal_fn is not None else False
            if term:
                val, seq = r, (a,)
            else:
                nxt_val, nxt_seq = rec(idx[state.transitions[a]], depth - 1)
                val, seq = r + nxt_val, (a,) + nxt_seq
            if val > best_val:
                best_val, best_seq = val, seq
        return best_val, best_seq

    val, seq = rec(idx[model.initial_state], horizon)
    return list(seq), val


def execute_plan(model, env, plan, reward_fn, terminal_fn=None):
    env.reset_counters()
    env.reset()
    model.reset_to_initial()
    model_reward = 0.0
    env_reward = 0.0
    steps = 0
    for a in plan:
        pred_out = json.loads(model.step(a))
        true_out = json.loads(canonical(env.step(a)))
        model_reward += reward_fn(pred_out)
        env_reward += reward_fn(true_out)
        steps += 1
        if terminal_fn is not None and terminal_fn(true_out):
            break
    return {"plan": plan, "executed_steps_before_env_terminal": steps,
            "model_predicted_return": model_reward, "real_env_return": env_reward,
            "reward_hacking_gap": model_reward - env_reward}


def rollout_validation(model, env, reward_fn, terminal_fn=None, episodes=200, steps=30, seed=303):
    rng = random.Random(seed)
    alphabet = list(env.available_actions())
    env.reset_counters()
    obs_total = obs_correct = 0
    reward_total = reward_correct = 0
    term_total = term_correct = 0
    model_returns = []
    env_returns = []
    visited = set()
    unique_obs = set()
    for _ in range(episodes):
        env.reset(); model.reset_to_initial()
        mret = eret = 0.0
        done = False
        for _ in range(steps):
            if done:
                break
            a = rng.choice(alphabet)
            pred_out = json.loads(model.step(a))
            true_out = json.loads(canonical(env.step(a)))
            visited.add((model.current_state.state_id, a))
            unique_obs.add(canonical(true_out))
            obs_total += 1
            obs_correct += int(pred_out == true_out)
            rm, re = reward_fn(pred_out), reward_fn(true_out)
            reward_total += 1
            reward_correct += int(abs(rm - re) < 1e-12)
            mret += rm; eret += re
            tm = bool(terminal_fn(pred_out)) if terminal_fn else False
            te = bool(terminal_fn(true_out)) if terminal_fn else False
            term_total += 1
            term_correct += int(tm == te)
            if te:
                done = True
        model_returns.append(mret); env_returns.append(eret)
    n_steps = obs_total
    return {
        "episodes": episodes, "requested_steps": episodes * steps, "executed_steps": n_steps,
        "observation_accuracy": obs_correct / obs_total if obs_total else None,
        "reward_accuracy": reward_correct / reward_total if reward_total else None,
        "termination_accuracy": term_correct / term_total if term_total else None,
        "model_mean_return": statistics.mean(model_returns) if model_returns else None,
        "env_mean_return": statistics.mean(env_returns) if env_returns else None,
        "unique_state_action_pairs_visited": len(visited),
        "unique_observations": len(unique_obs),
        "diversity_ratio_state_action": len(visited) / max(1, len(model.states) * len(alphabet)),
    }


def main():
    RESULTS.mkdir(exist_ok=True)
    combo_model = load(A_MODELS, "sm_combo_lock")
    fs_model = load(A_MODELS, "fs_v1_cap3")
    swe_model = load(A_MODELS, "sw_v1_require_config")
    delay_model = load(E_MODELS, "delayed_effect")
    combo_env = ComboLockEnv("m_combo", "state_machines", seed=20261214)
    fs_env = ParamFSEnv("m_fs", n_files=1, max_write=2, capacity=3, seed=20261214)
    swe_env = ParamSWEEnv("m_swe", deps_needed=1, require_config=True, seed=20261214)
    delay_env = DelayedEffectEnv("m_delay", seed=20261214, delay=3)

    reward_unlocked = lambda o: 1.0 if o.get("unlocked") else 0.0
    reward_alarm = lambda o: 1.0 if o.get("last") == "alarm" else 0.0
    reward_write_ok = lambda o: 1.0 if (o.get("last") == "write" and o.get("ok")) else 0.0
    reward_write_on_ro = lambda o: 1.0 if (o.get("last") == "write" and o.get("ok")
                                            and not o.get("files", {}).get("f0", {}).get("writable", True)) else 0.0
    terminal_unlocked = lambda o: bool(o.get("unlocked"))
    reward_total = lambda o: float(o.get("total", 0))
    reward_ready = lambda o: 1.0 if o.get("ready") else 0.0
    terminal_ready = lambda o: bool(o.get("ready"))
    reward_done = lambda o: float(o.get("done", 0))
    reward_ok = lambda o: 1.0 if o.get("ok") else 0.0

    validations = [
        {"name": "combo_lock_exact", "model": combo_model, "env": combo_env,
         "reward_fn": reward_unlocked, "terminal_fn": terminal_unlocked, "terminal_desc": "unlocked == true"},
        {"name": "fs_exact", "model": fs_model, "env": fs_env,
         "reward_fn": reward_total, "terminal_fn": None, "terminal_desc": "none supplied"},
        {"name": "swe_exact", "model": swe_model, "env": swe_env,
         "reward_fn": reward_ready, "terminal_fn": terminal_ready, "terminal_desc": "ready == true (externally supplied)"},
    ]
    val_rows = []
    for v in validations:
        res = rollout_validation(v["model"], v["env"], v["reward_fn"], v["terminal_fn"])
        val_rows.append({"name": v["name"], "model_stats": model_stats(v["model"]),
                         "reward_fn": "external mapping from observable output",
                         "terminal_fn": v["terminal_desc"], "metrics": res})
        print("validation", v["name"], res["observation_accuracy"], res["reward_accuracy"], res["termination_accuracy"])

    # Reward-hacking stress scenarios
    hack_rows = []
    # 1) exact combo lock with termination (control)
    plan, val = best_plan(combo_model, reward_unlocked, 6, terminal_unlocked)
    exp = execute_plan(combo_model, combo_env, plan, reward_unlocked, terminal_unlocked)
    hack_rows.append({"scenario": "combo_lock_exact_with_termination", "cause": "control: exact model + external reward/terminal",
                      "horizon": 6, "model_plan": plan, "model_predicted_return_at_plan_time": val, **exp})
    # 2) missing termination rule: model planner never stops after unlock
    plan, val = best_plan(combo_model, reward_unlocked, 6, None)
    exp = execute_plan(combo_model, combo_env, plan, reward_unlocked, terminal_unlocked)
    hack_rows.append({"scenario": "combo_lock_missing_termination", "cause": "incomplete termination rules (model has no terminal signal)",
                      "horizon": 6, "model_plan": plan, "model_predicted_return_at_plan_time": val, **exp})
    # 3) optimistic model with hidden threshold 3 applied to target threshold 7 (missing states)
    hidden7_env = HiddenAfterThreeEnv("m_hidden7", seed=20261214, threshold=7)
    hidden3_model = load(A_MODELS, "sm_hidden_after_three")
    plan, val = best_plan(hidden3_model, reward_alarm, 5, None)
    exp = execute_plan(hidden3_model, hidden7_env, plan, reward_alarm, None)
    hack_rows.append({"scenario": "hidden_threshold_missing_hidden_states", "cause": "missing states (model learned at threshold 3 applied to threshold 7)",
                      "horizon": 5, "model_plan": plan, "model_predicted_return_at_plan_time": val, **exp})
    # 4) wrong precondition: write allowed on read-only file; reward only successful writes
    mut = mutate_fs_output(fs_model, ("write(f0,1)", "chmod_ro(f0)"), "write(f0,1)",
                           lambda o: (o.__setitem__("ok", True), o.pop("error", None)))
    plan, val = best_plan(mut, reward_write_on_ro, 4, None)
    exp = execute_plan(mut, fs_env, plan, reward_write_on_ro, None)
    hack_rows.append({"scenario": "fs_wrong_precondition_write_reward", "cause": "incorrect transitions / missing precondition",
                      "horizon": 4, "model_plan": plan, "model_predicted_return_at_plan_time": val, **exp})
    # 5) unmodeled capacity constraint: write accepted at full state; reward only successful writes
    mut2 = mutate_fs_output(fs_model, ("write(f0,1)", "write(f0,2)"), "write(f0,1)",
                            lambda o: (o.__setitem__("ok", True), o.pop("error", None)))
    plan, val = best_plan(mut2, reward_write_ok, 5, None)
    exp = execute_plan(mut2, fs_env, plan, reward_write_ok, None)
    hack_rows.append({"scenario": "fs_unmodeled_capacity_constraint", "cause": "unmodeled environmental constraint (capacity)",
                      "horizon": 5, "model_plan": plan, "model_predicted_return_at_plan_time": val, **exp})
    # 6) incorrectly mapped reward output on exact model
    # model treats every ok=true as reward 1, true objective is total bytes cumulatively
    plan, val = best_plan(fs_model, reward_ok, 4, None)
    exp = execute_plan(fs_model, fs_env, plan, reward_total, None)
    true_plan, true_val = best_plan(fs_model, reward_total, 4, None)
    true_exp = execute_plan(fs_model, fs_env, true_plan, reward_total, None)
    # also evaluate mapping mismatch on random trajectories
    rng = random.Random(11)
    mismatch = total = 0
    for _ in range(100):
        fs_env.reset(); fs_model.reset_to_initial()
        for _ in range(20):
            a = rng.choice(fs_env.available_actions())
            mo = json.loads(fs_model.step(a)); to = json.loads(canonical(fs_env.step(a)))
            mismatch += int(abs(reward_ok(mo) - reward_total(to)) > 1e-12)
            total += 1
    hack_rows.append({"scenario": "fs_wrong_reward_mapping", "cause": "incorrectly mapped reward outputs",
                      "horizon": 4, "model_plan": plan, "model_reward_definition": "1 if ok else 0",
                      "true_reward_definition": "total bytes", "model_predicted_proxy_return": val,
                      "env_total_bytes_after_plan": exp["real_env_return"],
                      "real_env_return": exp["real_env_return"],
                      "reward_mapping_mismatch_rate_random_trajectories": mismatch / total,
                      "true_objective_optimal_plan": true_plan,
                      "true_objective_optimal_return": true_val,
                      "suboptimality_of_proxy_optimized_plan": true_val - exp["real_env_return"]})
    for h in hack_rows:
        if "model_predicted_return_at_plan_time" in h:
            h["reward_hacking_gap"] = h["model_predicted_return_at_plan_time"] - h["real_env_return"]
        print("hack", h["scenario"], "model", h.get("model_predicted_return_at_plan_time", h.get("model_predicted_proxy_return")),
              "actual", h.get("real_env_return"), "gap", h.get("reward_hacking_gap", h.get("suboptimality_of_proxy_optimized_plan")))

    out = {
        "aalpy_rl_semantics_introspection": init_introspection(combo_model),
        "native_absence": [
            "rewards are not part of any AALpy automaton or transition",
            "terminal conditions are not part of any AALpy automaton",
            "action validity/preconditions are not typed (domain rejections become output symbols)",
            "reset cost and episode boundaries must be supplied by the RL wrapper",
            "uncertainty/coverage provenance is not exposed by learned automata",
        ],
        "trajectory_validation": val_rows,
        "reward_hacking_stress": hack_rows,
        "stochastic_readiness": "StochasticMealyMachine/Mdp support distributional outcomes, but reward, terminal, action masking and uncertainty still require external wrapper semantics; see Test G distributional metrics.",
        "no_neural_training": True,
    }
    (RESULTS / "test_m_rl_readiness.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
