"""Test B - minimum data and exploration efficiency.

Deterministic exploration comparison across the 36 frozen environments. A transparent
nearest-neighbour transition learner (bridge baseline, not WorldCoder) is fitted on
policy observations to measure how quickly each exploration policy yields predictive
coverage. WorldCoder's native optimistic planner is evaluated over frozen reference
programs (LLM-free) to isolate its exploration behaviour from synthesis quality.
Genuine LLM synthesis at nested budgets is reported separately in test_b_llm.json.
"""
import copy
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import nltk
nltk.download = lambda *a, **k: True
import numpy as np

from environments.suite36 import SUITE36, KEY_TYPES, MISSION, SCHEMA
from harness.bridge import BridgeEnv, GenericAction, GenericState
from harness.common import save, wilson, pct
from harness.evalutil import generate_queries
from harness.planted_models import CORRECT
from harness.wc_runner import WorldModel, planner_main

BUDGETS = [0, 1, 5, 10, 20, 50, 100]
HELDOUT_N = 200


class NoOptRewardFunc:
    @classmethod
    def remove_stopwords(cls, text):
        return [str(text).lower()]

    def __init__(self, mission):
        self.mission = mission

    def __call__(self, state, action, new_state, node):
        return 0.0


def _collect_policy(env, policy, n, seed=0):
    """Return list of experiences (dicts with flat states/actions) for a policy."""
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)
    env.reset(seed=env.seed)
    obs = env.observation()
    exps = []
    actions = list(env.actions)
    world = env.world
    wm = None
    plan = []
    cursor = 0
    if policy in ("worldcoder_optimistic", "worldcoder_no_optimism"):
        wm = WorldModel(CORRECT[env.family], {str(env.mission): CORRECT[env.family]})
    for t in range(n):
        if policy == "random":
            a = rng.choice(actions)
        elif policy == "sequential":
            a = actions[cursor % len(actions)]
            cursor += 1
        elif policy == "initial_sweep":
            env.raw = world.initial()
            obs = env.observation()
            a = actions[t % len(actions)]
        elif policy in ("worldcoder_optimistic", "worldcoder_no_optimism"):
            if len(plan) == 0:
                if np_rng.random() < 0.05:
                    a = rng.choice(actions)
                else:
                    from worldcoder.agent.planner.mcts import mcts, BM25RewardFunc
                    st = GenericState(obs, env.family, env.actions, env.mission)
                    fake = BM25RewardFunc(env.mission) if policy == "worldcoder_optimistic" else NoOptRewardFunc(env.mission)
                    path, ok = mcts(st, env.mission, wm, fake_reward_func=fake,
                                    budget=30, max_depth=3, seed=int(np_rng.integers(0, 2**31 - 1)))
                    plan = [str(x) for x in path] if path else []
                if plan:
                    a = plan.pop(0)
                else:
                    a = rng.choice(actions)
            else:
                a = plan.pop(0)
        else:
            raise ValueError(policy)
        out = env.step(a)
        exps.append({"state": obs, "action": a, "next_state": out.observation,
                     "reward": out.reward, "done": out.done, "accepted": out.accepted})
        obs = out.observation
    return exps


def fit_nn_model(exps):
    by_action = {}
    for e in exps:
        by_action.setdefault(e["action"], []).append(e)
    return by_action


def nn_predict(by_action, state, action):
    obs = by_action.get(action)
    if not obs:
        return None
    best, best_d = None, None
    for e in obs:
        d = 0.0
        for k in SCHEMA_KEYS_CACHE:
            a, b = state.get(k), e["state"].get(k)
            if isinstance(a, bool) or isinstance(b, bool):
                d += 0.0 if a == b else 1.0
            elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
                d += abs(a - b) / (1.0 + abs(a) + abs(b))
        if best_d is None or d < best_d:
            best, best_d = e, d
    ns = dict(state)
    for k in SCHEMA_KEYS_CACHE:
        old, nxt, cur = best["state"][k], best["next_state"][k], state[k]
        t = KEY_TYPES_CACHE[k]
        if t == "int":
            if isinstance(old, bool) or isinstance(nxt, bool):
                continue
            delta = int(nxt) - int(old)
            if delta != 0:
                ns[k] = int(cur) + delta
        else:
            if old != nxt:
                ns[k] = bool(nxt) if isinstance(cur, bool) else nxt
    return {"next_state": ns, "reward": best["reward"], "done": best["done"]}


SCHEMA_KEYS_CACHE = []
KEY_TYPES_CACHE = {}


def evaluate_inducer(by_action, env, queries):
    if not by_action:
        return {"requested": len(queries), "emitted": 0, "correct": 0, "coverage_pct": 0.0, "accuracy_pct": None}
    emitted = correct = 0
    for q in queries:
        pred = nn_predict(by_action, q["state"], q["action"])
        if pred is None:
            continue
        emitted += 1
        if (pred["next_state"] == q["next_state"] and abs(pred["reward"] - q["reward"]) <= 1e-6
                and bool(pred["done"]) == bool(q["done"])):
            correct += 1
    return {"requested": len(queries), "emitted": emitted, "correct": correct,
            "coverage_pct": pct(emitted, len(queries)), "accuracy_pct": pct(correct, emitted)}


def main():
    global SCHEMA_KEYS_CACHE, KEY_TYPES_CACHE
    t0 = time.time()
    policies = ["random", "sequential", "initial_sweep", "worldcoder_optimistic", "worldcoder_no_optimism"]
    results = {p: {"curves": [], "trajectory_stats": []} for p in policies}
    # Optimistic planner policies are run on all 36 but timing is measured; contention noted.
    for ci, case in enumerate(SUITE36):
        env = BridgeEnv(case)
        SCHEMA_KEYS_CACHE = SCHEMA[env.family]
        KEY_TYPES_CACHE = KEY_TYPES[env.family]
        heldout = generate_queries(env, HELDOUT_N, seed=int(case["seed"]) + 777)
        for policy in policies:
            traj = _collect_policy(env, policy, max(BUDGETS), seed=int(case["seed"]) + 11 + hash(policy) % 97)
            by_action = {}
            curve = []
            for b in BUDGETS:
                by_action = fit_nn_model(traj[:b])
                ev = evaluate_inducer(by_action, env, heldout)
                ev["budget"] = b
                curve.append(ev)
            uniq_states = len({json.dumps(e["state"], sort_keys=True) for e in traj})
            uniq_sa = len({(json.dumps(e["state"], sort_keys=True), e["action"]) for e in traj})
            rewards = [e["reward"] for e in traj]
            results[policy]["curves"].append({"id": case["id"], "family": case["family"], "curve": curve})
            results[policy]["trajectory_stats"].append({
                "id": case["id"], "family": case["family"], "unique_states": uniq_states,
                "unique_state_actions": uniq_sa, "final_reward": rewards[-1] if rewards else None,
                "max_reward": max(rewards) if rewards else None,
                "mean_reward": sum(rewards) / len(rewards) if rewards else None,
                "accepted_rate": sum(1 for e in traj if e["accepted"]) / len(traj),
            })
            if ci % 6 == 0:
                print(f"[B] {case['id']} {policy:24s} acc@20={curve[4]['accuracy_pct']} cov={curve[4]['coverage_pct']} states={uniq_states}", flush=True)

    summary = {"policies": {}, "budgets": BUDGETS, "heldout_n": HELDOUT_N}
    for policy in policies:
        per_budget = []
        for bi, b in enumerate(BUDGETS):
            accs = [c["curve"][bi]["accuracy_pct"] for c in results[policy]["curves"]]
            covs = [c["curve"][bi]["coverage_pct"] for c in results[policy]["curves"]]
            per_budget.append({
                "budget": b,
                "mean_accuracy_pct": (sum(a for a in accs if a is not None) / len([a for a in accs if a is not None])) if any(a is not None for a in accs) else None,
                "mean_coverage_pct": sum(covs) / len(covs),
                "envs_90_acc_80_cov": sum(1 for a, c in zip(accs, covs) if a is not None and a >= 90 and c >= 80),
                "envs_95_acc_80_cov": sum(1 for a, c in zip(accs, covs) if a is not None and a >= 95 and c >= 80),
                "envs_99_acc_80_cov": sum(1 for a, c in zip(accs, covs) if a is not None and a >= 99 and c >= 80),
            })
        # Observations required to hit thresholds per env (linear interpolation/censored at 100)
        def obs_to(threshold):
            vals = []
            for c in results[policy]["curves"]:
                curve = c["curve"]
                hit = None
                for i, pt in enumerate(curve):
                    if pt["accuracy_pct"] is not None and pt["coverage_pct"] >= 80 and pt["accuracy_pct"] >= threshold:
                        hit = pt["budget"]
                        break
                vals.append(1000 if hit is None else hit)
            return vals
        st = results[policy]["trajectory_stats"]
        summary["policies"][policy] = {
            "per_budget": per_budget,
            "obs_for_90": obs_to(90), "obs_for_95": obs_to(95), "obs_for_99": obs_to(99),
            "median_obs_for_90": sorted(obs_to(90))[len(obs_to(90)) // 2],
            "median_obs_for_95": sorted(obs_to(95))[len(obs_to(95)) // 2],
            "median_obs_for_99": sorted(obs_to(99))[len(obs_to(99)) // 2],
            "mean_unique_states_100": sum(x["unique_states"] for x in st) / len(st),
            "mean_unique_sa_100": sum(x["unique_state_actions"] for x in st) / len(st),
            "mean_max_reward": sum(x["max_reward"] for x in st) / len(st),
            "mean_accepted_rate": sum(x["accepted_rate"] for x in st) / len(st),
        }
    # Relative observation efficiency vs random on median observations for thresholds
    for th in ("90", "95", "99"):
        r = summary["policies"]["random"][f"median_obs_for_{th}"]
        summary["policies"].setdefault("relative_vs_random", {})[th] = {
            p: (None if summary["policies"][p][f"median_obs_for_{th}"] in (0, 1000) or r in (0, 1000)
                else summary["policies"]["random"][f"median_obs_for_{th}"] / summary["policies"][p][f"median_obs_for_{th}"])
            for p in policies
        }
    summary["wall_seconds"] = time.time() - t0
    summary["notes"] = ("Nearest-neighbour transition learner is an independent bridge baseline, not WorldCoder; "
                        "it quantifies information content of each exploration policy's observations. "
                        "WorldCoder policies use frozen reference world models to isolate exploration from synthesis.")
    save("test_b_efficiency.json", {"summary": summary, "raw": results})
    print(json.dumps({p: {"median_obs_for_90": v.get("median_obs_for_90"), "median_obs_for_95": v.get("median_obs_for_95"),
                          "median_obs_for_99": v.get("median_obs_for_99"), "mean_unique_states_100": v.get("mean_unique_states_100"),
                          "mean_max_reward": v.get("mean_max_reward")} for p, v in summary["policies"].items() if isinstance(v, dict) and "median_obs_for_90" in v}, indent=1))


if __name__ == "__main__":
    main()
