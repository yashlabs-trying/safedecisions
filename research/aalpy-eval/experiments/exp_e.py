"""Test E: hidden state discovery, distinguishing sequences and counterfactual predictions."""
from __future__ import annotations

import copy
import json
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aalpy.automata import MealyState, MealyMachine
from environments.suite import HiddenAfterThreeEnv
from environments.hidden_envs import (
    DelayedEffectEnv,
    HiddenResourceModeEnv,
    TransactionHistoryEnv,
    UnobservableHiddenEnv,
)
from harness.core import (
    canonical,
    evaluate_model_on_env,
    model_from_dict,
    model_stats,
    model_to_dict,
    run_active_learning,
)

RESULTS = ROOT / "results"
MODELS = ROOT / "learned_models" / "E"


def exact_mealy_from_env(env, max_states=2000):
    """Enumerate reachable hidden states by copying env state (grading only)."""
    e0 = copy.deepcopy(env)
    e0.reset_counters()
    e0.set_budget(None)
    e0.reset()
    key0 = repr(e0.ground_truth_state())
    states = {key0: MealyState("q0")}
    order = [key0]
    queue = deque([(key0, e0)])
    while queue:
        key, cur = queue.popleft()
        st = states[key]
        for a in env.available_actions():
            nxt = copy.deepcopy(cur)
            out = canonical(nxt.step(a))
            k = repr(nxt.ground_truth_state())
            if k not in states:
                if len(order) >= max_states:
                    raise RuntimeError("state cap reached")
                states[k] = MealyState(f"q{len(order)}")
                order.append(k)
                queue.append((k, nxt))
            st.transitions[a] = states[k]
            st.output_fun[a] = out
    model = MealyMachine(states[key0], [states[k] for k in order])
    model.compute_prefixes()
    return model


def minimize_mealy(model):
    """Partition refinement; returns (minimal_state_count, block_map)."""
    states = model.states
    block = {s: 0 for s in states}
    while True:
        sigs = {}
        for s in states:
            sig = tuple(sorted((str(a), s.output_fun[a], block[s.transitions[a]]) for a in s.transitions))
            sigs[s] = sig
        unique = {sig: i for i, sig in enumerate(sorted(set(sigs.values())))}
        new_block = {s: unique[sigs[s]] for s in states}
        if len(set(new_block.values())) == len(set(block.values())):
            # verify same partition (not just count)
            if all((block[a] == block[b]) == (new_block[a] == new_block[b]) for a in states for b in states):
                return len(unique), new_block
        block = new_block


def distinguishing_profile(model):
    alphabet = list(model.get_input_alphabet())
    states = model.states
    if len(states) <= 1:
        return {"min_pair_distance": None, "max_pair_distance": None}
    per_pair = []
    for i in range(len(states)):
        for j in range(i + 1, len(states)):
            q = deque([(states[i], states[j], 0)])
            seen = {(id(states[i]), id(states[j]))}
            found = None
            while q:
                s1, s2, d = q.popleft()
                for a in alphabet:
                    if a not in s1.transitions or a not in s2.transitions:
                        continue
                    if s1.output_fun[a] != s2.output_fun[a]:
                        found = d + 1
                        q.clear()
                        break
                    t1, t2 = s1.transitions[a], s2.transitions[a]
                    # unordered pair is enough for distinguishability
                    key = tuple(sorted((id(t1), id(t2))))
                    if key not in seen:
                        seen.add(key)
                        q.append((t1, t2, d + 1))
                if found is not None:
                    break
            if found is not None:
                per_pair.append(found)
    return {"min_pair_distance": min(per_pair) if per_pair else None,
            "max_pair_distance": max(per_pair) if per_pair else None,
            "distinguishable_pairs": len(per_pair),
            "total_pairs": len(states) * (len(states) - 1) // 2}


def run_words(model, env, words):
    env.reset_counters()
    total = correct = 0
    failed_words = []
    for word in words:
        env.reset()
        model.reset_to_initial()
        ok = True
        for i, a in enumerate(word):
            true_out = canonical(env.step(a))
            try:
                pred = model.step(a)
            except KeyError:
                pred = None
            total += 1
            if pred == true_out:
                correct += 1
            else:
                ok = False
                if len(failed_words) < 5:
                    failed_words.append({"word": list(word), "step": i + 1, "true": true_out, "pred": pred})
        if ok:
            pass
    return {"critical_predictions": total, "correct": correct,
            "accuracy": correct / total if total else None, "failed_examples": failed_words}


def counterfactual_probe(model, env, h1, h2, suffix):
    def visible(hist):
        env.reset()
        for a in hist:
            env.step(a)
        return canonical(env.observe())

    def true_suffix(hist):
        env.reset()
        for a in hist:
            env.step(a)
        return [canonical(env.step(a)) for a in suffix]

    def model_suffix(hist):
        model.reset_to_initial()
        for a in hist:
            try:
                model.step(a)
            except KeyError:
                return None
        out = []
        for a in suffix:
            try:
                out.append(model.step(a))
            except KeyError:
                return None
        return out

    vis1, vis2 = visible(h1), visible(h2)
    t1, t2 = true_suffix(h1), true_suffix(h2)
    p1, p2 = model_suffix(h1), model_suffix(h2)
    return {
        "h1": list(h1), "h2": list(h2), "suffix": list(suffix),
        "visible_after_histories_equal": vis1 == vis2,
        "true_future_differs": t1 != t2,
        "model_future_differs": (p1 is not None and p2 is not None and p1 != p2),
        "model_suffix_h1": p1, "model_suffix_h2": p2,
        "true_suffix_h1": t1, "true_suffix_h2": t2,
        "model_h1_correct": p1 == t1, "model_h2_correct": p2 == t2,
    }


def make_cases():
    cases = []
    # Hidden-after-three (easy) and hidden-after-seven (long horizon)
    for name, threshold in [("hidden_after_three", 3), ("hidden_after_seven", 7), ("rare_hidden_ten", 10)]:
        env = HiddenAfterThreeEnv(name, seed=21, threshold=threshold)
        cases.append({
            "name": name,
            "env": env,
            "critical_words": [
                tuple(["activate"] * k + ["query"]) for k in range(0, threshold + 3)
            ] + [
                tuple(["activate"] * k) for k in range(1, threshold + 2)
            ],
            "counterfactual": (tuple(["activate"] * (threshold - 2)),
                               tuple(["activate"] * (threshold - 1)),
                               tuple(["activate"])),
            "expected_hidden_note": f"activation counter threshold={threshold}",
        })
    env = HiddenResourceModeEnv("hidden_resource_mode", seed=21)
    cases.append({
        "name": "hidden_resource_mode", "env": env,
        "critical_words": [
            ("alloc", "alloc", "alloc"), ("toggle_boost", "alloc", "alloc", "alloc", "alloc"),
            ("alloc", "toggle_boost", "alloc", "alloc", "alloc"),
            ("toggle_boost", "toggle_boost", "alloc", "toggle_boost", "alloc", "alloc", "alloc"),
        ],
        "counterfactual": (("alloc",), ("toggle_boost", "alloc"), ("alloc", "alloc")),
        "expected_hidden_note": "hidden boost changes capacity 2<->4",
    })
    env = TransactionHistoryEnv("transaction_history", seed=21)
    cases.append({
        "name": "transaction_history", "env": env,
        "critical_words": [
            ("stage", "commit"), ("stage", "stage", "commit"), ("stage", "stage", "rollback", "commit"),
            ("stage", "stage", "stage", "commit", "stage", "rollback"),
        ],
        "counterfactual": (("stage",), ("stage", "stage"), ("commit",)),
        "expected_hidden_note": "staged value hidden until commit/rollback",
    })
    env = DelayedEffectEnv("delayed_effect", seed=21, delay=3)
    cases.append({
        "name": "delayed_effect", "env": env,
        "critical_words": [
            ("enqueue", "process", "process", "process", "process"),
            ("enqueue", "process", "process", "process", "enqueue", "process", "process", "process", "process"),
        ],
        "counterfactual": (("enqueue", "process"), ("enqueue", "process", "process"), ("process", "process")),
        "expected_hidden_note": "hidden cooldown delays successful process",
    })
    env = UnobservableHiddenEnv("unobservable_hidden", seed=21)
    cases.append({
        "name": "unobservable_hidden", "env": env,
        "critical_words": [("tick", "query"), ("tick", "tick", "tick", "query")],
        "counterfactual": (("tick",), ("tick", "tick"), ("tick", "query")),
        "expected_hidden_note": "hidden counter has no observable effect (must alias)",
    })
    return cases


def main():
    RESULTS.mkdir(exist_ok=True)
    MODELS.mkdir(parents=True, exist_ok=True)
    rows = []
    for case in make_cases():
        env = case["env"]
        if "indistinguishable" in env.tags:
            exact = None
            hidden_states = "unbounded"
            minimal_states = 1
            exact_dist = {"min_pair_distance": None, "max_pair_distance": None}
        else:
            exact = exact_mealy_from_env(env)
            hidden_states = len(exact.states)
            minimal_states, _ = minimize_mealy(exact)
            exact_dist = distinguishing_profile(exact)
        model, metrics, qlog, _ = run_active_learning(
            "lstar", env, budget=15000, time_budget=7.0, oracle_kind="state_prefix",
            seed=20261214, max_learning_rounds=50)
        row = {
            "name": case["name"],
            "expected_hidden_note": case["expected_hidden_note"],
            "reachable_hidden_states": hidden_states,
            "minimal_observable_states": minimal_states,
            "exact_model_stats": model_stats(exact) if exact is not None else None,
            "exact_distinguishing_profile": exact_dist,
            "learner_metrics": metrics,
            "learned_states": len(model.states) if model else None,
            "learned_model_stats": model_stats(model) if model else None,
            "state_discovery_ratio": (len(model.states) / minimal_states) if model else None,
            "exact_state_count_match": (len(model.states) == minimal_states) if model else False,
        }
        if model is not None:
            row["heldout_eval"] = evaluate_model_on_env(model, env, episodes=100, steps=30, seed=404)
            row["critical_eval"] = run_words(model, env, case["critical_words"])
            row["learned_distinguishing_profile"] = distinguishing_profile(model)
            row["counterfactual"] = counterfactual_probe(model, env, *case["counterfactual"])
            (MODELS / f"{case['name']}.json").write_text(
                json.dumps(model_to_dict(model), indent=1, sort_keys=True) + "\n")
        rows.append(row)
        print(f"{case['name']:24s} hidden={hidden_states} minimal={minimal_states} learned={row['learned_states']} "
              f"aborted={metrics['aborted']} actions={metrics['real_actions']} "
              f"cf_model_diff={row.get('counterfactual', {}).get('model_future_differs')} "
              f"critical_acc={row.get('critical_eval', {}).get('accuracy')} "
              f"heldout_acc={row.get('heldout_eval', {}).get('accuracy')}", flush=True)
    out = {"rows": rows, "definitions": {
        "reachable_hidden_states": "BFS over ground-truth hidden states (grading only)",
        "minimal_observable_states": "partition-refinement minimization of exact Mealy behavior",
        "state_discovery_ratio": "learned states / minimal observable states",
        "counterfactual": "two histories with equal visible observation and a shared suffix whose true future differs",
    }}
    (RESULTS / "test_e_hidden_state.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
